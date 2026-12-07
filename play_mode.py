from pico2d import *
import sys
import math
import game_framework
import game_world
from player import Player
from body import Body, BODY_HALF_W, BODY_BOX_H
from background import Background
from collision import CollisionMap
from overlay import OverlaySet
from bullet import Bullet
from thrown_ui import ThrownUI
from ui_item import ITEM_CLASSES, UIItem
from pedestal import UIPedestal
from hud import HUD
from grunt import Grunt
from miner import Miner
from peddler import Peddler
from dynamite import Explosion
from boss import Boss
from show import Show
from ambient import Ambient
from boss_attacks import BossBullet, EnergyBall, BlastExplosion
from enemy import Enemy
import pathfind
import sound
import window_bar
import random
from exit_gate import ExitGate
from effects import Shards
from score import Score
from thief import Thief
from thief_director import ThiefDirector
import stages
import camera
import fx
from config import SCREEN_H, PLAYER_SPEED, MINION_SPEED_MUL

player = None
background = None
items = []
pedestals = []
hud = None
enemies = []
exit_gate = None
score = None
thieves = None
mouse_screen = (0, 0)     # 마우스 화면 좌표 (pico2d 기준, 아래가 0)
STAGE_KEYS = {SDLK_F1: 0, SDLK_F2: 1, SDLK_F3: 2, SDLK_F4: 3}
stage_no = 0              # 지금 스테이지 (stages.STAGES 의 번호)
carry = None              # 앞 스테이지에서 이어받는 점수 기록 (새 게임이면 None)
stage = None
boss = None               # 보스 스테이지의 두목 (다른 스테이지는 None)
boss_down_t = 0.0         # 두목이 쓰러진 뒤 흐른 시간
wind_ch = -1              # 맵에 깔리는 바람 소리 채널


def handle_events():
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            open_pause()
        elif event.type == SDL_KEYDOWN and event.key in STAGE_KEYS and STAGE_KEYS[event.key] < len(stages.STAGES):
            go_stage(STAGE_KEYS[event.key])                     # 테스트용: F1~F4 로 그 스테이지를 바로 시작 (F4 보스)
        elif event.type == SDL_MOUSEMOTION:
            read_mouse(event.x, event.y)
            player.set_aim(*camera.to_world(*mouse_screen))    # 같은 프레임에 누른 Q·클릭도 새 위치로
        elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
            read_mouse(event.x, event.y)
            player.set_aim(*camera.to_world(*mouse_screen))
            player.fire()
        else:
            player.handle_event(event)


def open_pause():
    """일시 정지: 시간이 멈추고 이어서·다시·나가기 중 고름 (ESC, 창 최소화)"""
    import pause_mode
    sound.play('pause')
    player.held = set()                                 # 누르고 있던 이동 키는 놓은 것으로 (멈춘 동안 떼면 놓침)
    game_framework.push_mode(pause_mode)


def init():
    global player, background, items, pedestals, hud, enemies, exit_gate, score, thieves, stage, boss, boss_down_t
    stage = stages.STAGES[stage_no]
    fx.reset()
    background = Background(stage.FOLDER)
    game_world.add_object(background, 0)
    camera.set_bounds(background.pixel_w, background.pixel_h)
    collision = CollisionMap(stage.FOLDER)
    overlays = OverlaySet(stage.FOLDER)
    game_world.extra_sources.append(overlays.visible)    # 건물 윗부분이 캐릭터를 가리게
    Body.collision = Bullet.collision = ThrownUI.collision = collision
    pathfind.build(collision)          # 적 길찾기 격자 (맵마다 한 번)
    fit_layout()                       # 배치 자리가 벽 안이거나 갈 수 없는 곳이면 가까운 갈 수 있는 곳으로
    is_boss = getattr(stage, 'IS_BOSS', False)
    exit_gate = ExitGate(*pick_exit())
    if not is_boss:                    # 보스 스테이지는 출구가 없음 (소환된 도둑만 협곡 입구로 달아남)
        game_world.add_object(exit_gate, 1)
    items = [ITEM_CLASSES[k](x, y) for k, x, y in layout['items']]
    game_world.add_objects(items, 1)
    for k in getattr(stage, 'BUILTIN_UI', ()):       # 기본으로 가진 UI: 맵에 없고 손·거치대도 차지하지 않고 늘 켜져 있음
        it = ITEM_CLASSES[k](0, 0)
        it.owner = 'builtin'
        items.append(it)
    Player.items = UIItem.all = items
    UIItem.has_durability = stage.ITEM_DURABILITY     # 스테이지 2부터 UI 가 폭발에 닳음 (PRD 2.2.1)
    UIItem.on_broken = on_ui_broken
    score = Score(items)
    if carry:
        score.load(carry)                 # 점수·처치 수·최대 콤보·되찾은 UI 는 다음 스테이지로 이어짐 (PRD 2.2.2)
    Enemy.score = score
    score.chasing = lambda: any(t.state == 'flee' for t in Enemy.group if t.who == 'thief')
    pedestals = [UIPedestal(x, y) for x, y in layout['pedestals']]
    game_world.add_objects(pedestals, 1)
    Body.pedestals = pedestals
    for ped in pedestals:
        pathfind.nav.block_rect(*ped.get_bb())
    pathfind.nav.prepare(exit_gate.x, exit_gate.y)     # 도둑이 맵 어디서든 출구로 달아날 길을 미리 깔아 둠
    Bullet.obstacles = pedestals
    enemies = [Grunt(x, y) for x, y in layout['grunts']]
    enemies += [Miner(x, y) for x, y in layout['miners']]
    enemies += [Peddler(x, y) for x, y in layout['peddlers']]
    Peddler.on_spray = on_fake_spray
    boss, boss_down_t = None, 0.0
    if is_boss:
        boss = Boss(*layout['boss'])
        Boss.summon_spots = layout['summon']
        Boss.on_summon = on_boss_summon
        Boss.on_phase = on_boss_phase
        Boss.on_steal = on_boss_steal
        Boss.on_drop_stolen = on_boss_drop
        enemies.append(boss)
    game_world.add_objects(enemies, 1)
    Enemy.group = enemies
    Bullet.targets = ThrownUI.targets = enemies
    ThrownUI.on_shatter = on_thrown_shatter
    player = Player(*layout['start'])
    game_world.add_object(player, 1)
    Enemy.target = player
    Explosion.targets_player = player
    Explosion.items = items
    BossBullet.collision = EnergyBall.collision = collision
    BossBullet.obstacles = EnergyBall.obstacles = pedestals
    BossBullet.target = EnergyBall.target = BlastExplosion.target = player
    BlastExplosion.items = items
    Enemy.drop_pool = [k for k, c in ITEM_CLASSES.items() if c.is_enemy_ui and (is_boss or k != 'boss_phase')]   # 페이즈 표시기는 두목만 떨어뜨림
    Enemy.on_drop = on_enemy_ui_drop
    Player.on_receive = on_receive
    Enemy.show_hp = lambda: 'enemy_hp' in hud.active_kinds()
    Enemy.show_alarm = lambda: 'enemy_alarm' in hud.active_kinds()
    Boss.show_phase = lambda: 'boss_phase' in hud.active_kinds()
    Thief.exit_gate = exit_gate
    Thief.on_steal = on_thief_steal
    Thief.on_escape = on_thief_escape
    Thief.leave_trail = lambda: 'minimap' not in hud.active_kinds()
    thieves = ThiefDirector(player, layout['thieves'])
    if is_boss:
        thieves.timer = float('inf')       # 보스전에서는 도둑이 저절로 나오지 않고 두목이 부를 때만
    thieves.on_appear = on_thief_appear
    game_world.add_object(thieves, 0)
    hud = HUD(player, items, pedestals, f'{stage.FOLDER}/minimap.png', background.pixel_w, background.pixel_h)
    hud.score = score
    hud.show = Show(stage.NAME, boss=is_boss)
    hud.enemies = Enemy.group
    hud.exit_gate = None if is_boss else exit_gate
    hud.boss = boss
    hud.fake_exits = [(x, y) for x, y, _ in layout['exits'] if (x, y) != (exit_gate.x, exit_gate.y)]
    game_world.add_object(Ambient(stage), 1)
    game_world.add_object(hud, 2)
    if boss is not None:
        hud.alert('결투 시작!', (255, 90, 70), 2.5)
    global wind_ch
    sound.music('boss' if is_boss else 'stage')
    wind_ch = sound.loop('wind')                  # 사막 바람 (음악 밑에 작게 계속)
    hide_cursor()      # 마우스 커서 대신 조준선 UI 가 있어야 조준점이 보임


def eul(word):
    """'을/를' 고르기: 마지막 글자에 받침이 있으면 '을'"""
    ch = word[-1]
    if '가' <= ch <= '힣':
        return word + ('을' if (ord(ch) - 0xAC00) % 28 else '를')
    return word + '를'


def on_enemy_ui_drop(kind, x, y):
    """맞은 적 옆 바닥에 적 UI 가 떨어짐 (몸에 가리지 않게 조금 옆, 막힌 곳이면 발밑)"""
    item = ITEM_CLASSES[kind](x, y - 4)
    for dx in (36, -36):
        if not player.blocked(x + dx, y - 4):
            item.x = x + dx
            break
    items.append(item)
    game_world.add_object(item, 1)
    sound.play_at('coin', x, y)
    hud.alert(f'{item.name} 떨어짐!', (150, 220, 255), 2.5)


def on_ui_broken(item):
    """내구도가 0 이 된 UI: 누가 들고 있든 떼어 내고 산산조각 (PRD 2.2.1)"""
    x, y, h = item.x, item.y, 40
    if item in player.hands:
        player.hands[player.hands.index(item)] = None
        x, y, h = player.x, player.y, 70
    for ped in pedestals:
        if ped.item is item:
            ped.item = None
            h = 60
    for e in Enemy.group:
        if e.carried is item:
            e.carried = None
            x, y, h = e.x, e.y, 120
    game_world.add_object(Shards(item.image, x, y, h), 1)
    sound.play_at('broken', x, y)
    if not item.is_fake:
        hud.alert(f'{item.name} 파괴!', (255, 110, 90), 2.5)


def on_fake_spray(kind, x, y):
    """약장수가 뿌린 가짜 UI: 겉모습은 진짜와 똑같음 (PRD 2.5)"""
    item = ITEM_CLASSES[kind](x, y)
    item.is_fake = True
    items.append(item)
    game_world.add_object(item, 1)


def on_thrown_shatter(item, x, y):
    """던진 UI 가 부서짐: 가짜였으면 +200 (PRD 2.5 가짜 UI 파괴)"""
    if item.is_fake:
        sound.play('coin')
        gained = score.add(200)
        score.popup(x, y, f'가짜 +{gained}' if gained else '가짜!', (200, 140, 255))
        hud.alert('가짜 UI 를 부쉈다!', (200, 140, 255), 2.0)


def on_receive(item):
    """UI 가 보안관 손에 들어올 때마다"""
    if not item.claimed:
        item.claimed = True
        on_claim(item)
    if item.stolen_at is not None:
        on_recover(item)


def on_recover(item):
    """도둑에게 빼앗긴 UI 를 되찾음 (PRD 2.10 추격 보상)
    +300, 5초 안에 되찾으면 +200, 미니맵 없이 흔적만으로 되찾으면 +300"""
    fast = score.clock - item.stolen_at <= 5.0
    by_trail = not item.seen_on_map          # 미니맵 없이 빛 흔적만 따라가 되찾음
    item.stolen_at = None
    sound.play('coin')
    score.recovered += 1
    base = 300 + (200 if fast else 0) + (300 if by_trail else 0)
    gained = score.add(base)
    text = f'{item.name} {"빠른 " if fast else ""}회수!'
    if gained:
        text += f'  +{gained}'
        score.popup(player.x, player.y + 20, f'+{gained}', (140, 255, 160))
    hud.alert(text, (140, 255, 160), 3.0)
    hud.turn_on(item.kind)
    if by_trail:
        hud.alert('흔적만으로 찾아냈다!', (255, 230, 140), 3.0)


def on_claim(item):
    """적 UI 를 처음 손에 넣으면 +500 (PRD 2.9 적 UI 획득)"""
    if item.is_enemy_ui:
        sound.play('coin')
        gained = score.add(500)
        if gained:
            score.popup(player.x, player.y + 20, f'+{gained}', (150, 220, 255))
        hud.alert(f'{eul(item.name)} 손에 넣었다!', (150, 220, 255), 2.5)


layout = {}          # 이번 스테이지의 실제 배치 (fit_layout 이 채움)


def fit_layout():
    """스테이지 배치를 지금 충돌 그림에 맞춤. 벽 안이거나 시작 지점에서 갈 수 없는 자리는
    가장 가까운 갈 수 있는 곳으로 옮기고(옮긴 자리는 콘솔에 알림), 근처에 갈 곳이 없으면 뺌"""
    nav = pathfind.nav
    sx, sy = stage.PLAYER_START
    start = nav.snap(sx, sy, {nav.nearest_open(*nav.to_cell(sx, sy), r=40)}) or (sx, sy)
    reach = nav.reach(*start)

    def free(x, y):                               # 사람 몸 크기가 그 자리에 들어가는지
        return not Body.collision.blocks_walk(x - BODY_HALF_W, y, x + BODY_HALF_W, y + BODY_BOX_H)

    def fit(name, pts):
        out = []
        for pt in pts:
            x, y = pt[-2], pt[-1]
            q = nav.snap(x, y, reach, free)
            if q is None:
                print(f'[배치] {stage.NAME}: {name} {int(x)},{int(y)} 근처에 갈 수 있는 곳이 없어 뺌')
                continue
            if q != (x, y):
                print(f'[배치] {stage.NAME}: {name} {int(x)},{int(y)} → {int(q[0])},{int(q[1])} (벽 안이거나 갈 수 없는 곳)')
            out.append(tuple(pt[:-2]) + q)
        return out
    layout.clear()
    layout['start'] = start
    layout['items'] = fit('UI', stage.build_items())
    layout['pedestals'] = fit('거치대', stage.build_pedestals())
    layout['grunts'] = fit('갱단원', stage.build_grunts())
    layout['miners'] = fit('광부', stage.build_miners())
    layout['peddlers'] = fit('약장수', stage.build_peddlers())
    layout['thieves'] = fit('도둑 등장', stage.THIEF_SPAWNS)
    layout['summon'] = fit('소환 자리', getattr(stage, 'SUMMON_SPOTS', []))
    layout['boss'] = (fit('두목', [stage.BOSS_START]) or [stage.BOSS_START])[0] if hasattr(stage, 'BOSS_START') else None
    exits = []
    for x, y, name in stage.EXIT_CANDIDATES:
        q = nav.snap(x, y, reach, free)
        if q is None:
            print(f'[배치] {stage.NAME}: 출구 {name} 에 갈 수 없어 뺌')
            continue
        if q != (x, y):
            print(f'[배치] {stage.NAME}: 출구 {name} {int(x)},{int(y)} → {int(q[0])},{int(q[1])}')
        exits.append((q[0], q[1], name))
    layout['exits'] = exits or list(stage.EXIT_CANDIDATES)


def pick_exit():
    """열릴 출구: 스테이지 1 은 한 곳 고정(규칙 학습용), 나머지는 무작위 (PRD 2.8.1).
    무작위일 때 시작 지점에서 걸어서 가장 가까운 후보는 빼서, 출구가 바로 옆에 열려 금방 끝나는 판이 없게 함"""
    cands = layout['exits']
    fixed = getattr(stage, 'EXIT_FIXED', None)
    if fixed is not None:
        return next(c for c in cands if c[2] == fixed)
    if len(cands) <= 2:
        return random.choice(cands)
    sx, sy = layout['start']

    def walk_len(c):
        path = pathfind.nav.find(sx, sy, c[0], c[1], limit=10 ** 6) or []
        pts = [(sx, sy)] + path
        return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])) if path else 1e9
    nearest = min(cands, key=walk_len)
    return random.choice([c for c in cands if c is not nearest])


def on_boss_summon(kind, x, y):
    """두목이 휘파람으로 부른 부하: 곧바로 보안관을 노림"""
    if kind == 'thief':
        m = Thief(x, y)
    else:
        m = {'grunt': Grunt, 'miner': Miner, 'peddler': Peddler}[kind](x, y)
        if kind == 'grunt':
            m.last_seen = (player.x, player.y)
            m.face_toward(player.x - x, player.y - y)
            m.set_state('chase')
    m.speed_cap = PLAYER_SPEED * MINION_SPEED_MUL      # 부하는 보안관보다 느림 (피해 다닐 수 있게)
    game_world.add_object(m, 1)
    Enemy.group.append(m)
    if kind == 'thief':
        on_thief_appear(m)
    return m


def on_boss_phase(phase):
    text = {2: '두목이 휘파람을 분다! (페이즈 2: 부하 소환)', 3: '두목이 기를 모은다! (페이즈 3: 붉은 에너지탄)'}[phase]
    sound.play('boss_roar')
    hud.alert(text, (255, 110, 80), 3.5)


def on_boss_steal(item):
    item.stolen_at = score.clock
    hud.alert(f'두목이 {eul(item.name)} 빼앗아 갔다!', (255, 120, 90), 3.0)


def on_boss_drop(item):
    sound.play_at('coin', item.x, item.y)
    hud.alert(f'{item.name} 떨어짐! 주워라!', (140, 255, 160), 2.5)


def on_thief_appear(thief):
    hud.alert('무법자 도둑 출현!', (255, 200, 80), 3.0)
    hud.show.wanted()
    hud.point_at(thief)


def on_thief_steal(thief, item):
    item.stolen_at = score.clock
    item.seen_on_map = False
    hud.alert(f'{item.name} 도난!')


def on_thief_escape(thief, item):
    """도둑이 UI 를 들고 나가면 그 UI 는 이 스테이지에서 잃고 500점 깎임 (점수판이 없어도)"""
    score.penalty(500)
    sound.play('escape')
    name = item.name if item else 'UI'
    hud.alert(f'도둑이 {eul(name)} 가지고 달아났다!  -500', (255, 120, 90), 3.5)


def finish():
    sound.stop(wind_ch, 'wind')
    sound.stop_all()
    game_world.clear()
    Bullet.live.clear()


def update_world():
    """맵 위의 모든 것을 한 프레임 진행 (게임 오버 화면 뒤에서도 계속 돌아감)"""
    game_world.update()
    score.update()
    if 'minimap' in hud.active_kinds():
        for i in items:
            if i.stolen_at is not None:
                i.seen_on_map = True
    camera.follow(player.x, player.y + 40)


def read_mouse(ex=None, ey=None):
    """마우스 위치를 게임 화면 좌표로 (아래가 0).
    이벤트 좌표가 없으면 지금 위치를 바로 읽음 (움직임 이벤트를 기다리지 않아 조준선이 늦게 따라오지 않음).
    창 버튼이 켜져 있으면(window_bar) 게임 화면이 창 크기에 맞춰 늘어나 그려지므로: 이벤트 좌표는 SDL 이 이미
    게임 화면 좌표로 바꿔 주고, 지금 위치는 창 좌표라 게임 화면 좌표로 바꿈 (창 확대·윈도우 화면 배율 모두).
    그렇지 않으면 창 크기와 실제 그려지는 화소 크기의 비율(윈도우 화면 배율)로 맞춤"""
    global mouse_screen
    import ctypes
    from sdl2 import (SDL_GetMouseState, SDL_GetMouseFocus, SDL_GetWindowSize, SDL_GetRendererOutputSize,
                      SDL_RenderGetLogicalSize, SDL_RenderWindowToLogical)
    from pico2d import pico2d as _p
    lw, lh = ctypes.c_int(), ctypes.c_int()
    SDL_RenderGetLogicalSize(_p.renderer, ctypes.byref(lw), ctypes.byref(lh))
    scaled = lw.value > 0
    if ex is None:
        if not SDL_GetMouseFocus():                 # 마우스가 창 밖이면 마지막 위치 그대로
            return
        x, y = ctypes.c_int(), ctypes.c_int()
        SDL_GetMouseState(ctypes.byref(x), ctypes.byref(y))
        ex, ey = x.value, y.value
        if scaled:
            fx_, fy_ = ctypes.c_float(), ctypes.c_float()
            SDL_RenderWindowToLogical(_p.renderer, ex, ey, ctypes.byref(fx_), ctypes.byref(fy_))
            ex, ey = fx_.value, fy_.value
    if scaled:
        mouse_screen = (ex, SCREEN_H - 1 - ey)
        return
    ww, wh = ctypes.c_int(), ctypes.c_int()
    rw, rh = ctypes.c_int(), ctypes.c_int()
    SDL_GetWindowSize(_p.window, ctypes.byref(ww), ctypes.byref(wh))
    SDL_GetRendererOutputSize(_p.renderer, ctypes.byref(rw), ctypes.byref(rh))
    sx = rw.value / ww.value if ww.value and rw.value else 1.0      # 창 좌표 → 실제로 그려지는 화소 좌표
    sy = rh.value / wh.value if wh.value and rh.value else 1.0
    h = rh.value or SCREEN_H
    mouse_screen = (ex * sx, h - 1 - ey * sy)

def update():
    global boss_down_t
    real = game_framework.frame_time
    fx.update(real)
    game_framework.frame_time = real * fx.scale()      # 슬로 모션·컷인 멈춤
    update_world()
    game_framework.frame_time = real
    read_mouse()
    player.set_aim(*camera.to_world(*mouse_screen))
    hud.mouse = mouse_screen   # 카메라가 움직여도 조준점이 마우스를 따라가게
    if window_bar.hovering():  # 창 버튼 위에서는 윈도우 커서로
        show_cursor()
    else:
        hide_cursor()          # 다른 창을 다녀와도 윈도우 커서가 다시 보이지 않게 (조준선이 커서 역할)
    if player.hp <= 0:
        end_stage('gameover', ['보안관이 쓰러졌다'])
    elif boss is not None:
        if not boss.alive:
            boss_down_t += game_framework.frame_time
            if boss_down_t > 2.6:                        # 쓰러지는 모습을 보여 준 뒤 클리어
                bonus = clear_bonus()
                base = clear_points()
                end_stage('clear', ['갱단 두목 "UI 수집가"를 쓰러뜨렸다',
                                    f'클리어 점수 +{base:,}   끝까지 지킨 UI 보너스 +{bonus:,}'])
    elif exit_gate.reached(player):
        bonus = clear_bonus()
        base = clear_points()
        end_stage('clear', [f'{exit_gate.name} 출구로 빠져나왔다',
                            f'탈출 점수 +{base:,}   끝까지 지킨 UI 보너스 +{bonus:,}'])


def draw_world():
    game_world.render()


def draw():
    clear_canvas()
    draw_world()
    update_canvas()


def kept_items():
    """끝까지 지킨 내 UI: 손에 들었거나 거치대에 올려 둔 것 (적 UI 는 빼고)"""
    return [i for i in items if i.owner in ('player', 'pedestal') and not i.is_enemy_ui and not i.is_fake]


CLEAR_POINTS = (1000, 2000, 3000, 5000)    # 스테이지를 빠져나오기만 해도 받는 기본 점수 (점수판·배율과 상관없이)


def clear_points():
    """탈출 기본 점수: 뒤 스테이지일수록 큼"""
    return score.reward(CLEAR_POINTS[min(stage_no, len(CLEAR_POINTS) - 1)])


def clear_bonus():
    """스테이지 클리어: 남은 UI 1개당 +300, 내구도 100% 인 UI 1개당 +200 더 (PRD 2.9)"""
    kept = kept_items()
    base = 300 * len(kept) + 200 * sum(1 for i in kept if i.durability >= 100)
    return score.add(base)


def go_stage(no, keep=None):
    """no 번째 스테이지를 새로 시작. keep 은 이어받을 점수 기록 (None 이면 0점부터)"""
    global stage_no, carry
    stage_no, carry = no, keep
    import loading_mode
    loading_mode.go(sys.modules[__name__], no)          # 로딩 화면을 거쳐 시작


def next_stage():
    """클리어 뒤 다음 스테이지로: 체력·UI 는 새로, 점수는 이어서 (PRD 2.2.2, 2.2.4)"""
    go_stage(stage_no + 1, score.save())


def new_game():
    """게임 오버나 마지막 스테이지 클리어 뒤: 스테이지 1 부터 0점으로"""
    go_stage(0)


def to_title():
    import title_mode
    import loading_mode
    loading_mode.go(title_mode)


def end_stage(kind, lines):
    """클리어·게임 오버: 결과 화면을 위에 띄움 (점수·처치·최대 콤보·되찾은 UI·블라인드 시간).
    게임이 끝나면(게임 오버, 마지막 클리어) 랭크를 매기고 순위표에 기록 (PRD 2.9)"""
    import result_mode
    import ranking
    blind = int(score.blind_time)
    lines = lines + [f'처치 {score.kills}   최대 콤보 {score.max_combo}   되찾은 UI {score.recovered}   '
                     f'블라인드 {blind // 60}분 {blind % 60:02d}초',
                     f'최종 점수 {score.value:,}']
    last = stage_no + 1 >= len(stages.STAGES)
    over = kind == 'gameover' or last
    if kind == 'clear' and last:
        lines.insert(0, '모든 스테이지를 지나 왔다!')
    info = {'kind': kind, 'lines': lines, 'next': kind == 'clear' and not last, 'stage': stage.NAME,
            'over': over}
    if over:
        grade = ranking.grade(score.value, kind == 'clear')
        place, rows = ranking.add(score.value, grade, score.max_combo)
        info.update(grade=grade, place=place, record=rows[place - 1]['id'] if place else None)
    result_mode.info = info
    sound.music('clear' if kind == 'clear' else 'gameover', repeat=False)
    game_framework.push_mode(result_mode)


def pause():
    pass


def resume():
    hide_cursor()
