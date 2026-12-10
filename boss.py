"""갱단 두목 "UI 수집가" (PRD 2.7)
페이즈는 체력으로 바뀜 (66%, 33%). 모든 페이즈에서 쌍권총을 쏘고, 페이즈마다 기술이 하나씩 더해짐.
  1. UI 강탈: 보안관이 가장 아끼는 UI 를 마법으로 끌어당겨 가져감. 때리면 가끔 하나씩 떨어뜨림
  2. 소환: 휘파람으로 앞 스테이지의 부하를 부름 (보안관의 상황을 보고 골라 부름)
  3. 필살: 기를 모았다가 거대한 붉은 에너지탄. 모으는 동안이 피할 기회

멍청하지 않게:
  - 보안관과 일정 거리를 두고 옆으로 돌며 싸우고, 너무 붙으면 물러나고, 벽에 막히면 반대로 돔
  - 보안관이 움직이는 방향을 읽고 앞질러 쏨 (한 연사 안에서 예측 사격과 정조준을 섞어 양쪽 회피를 다 막음)
  - 날아오는 총알을 보고 옆으로 피함 (쿨타임 있음)
  - 시야가 막히면 길찾기로 돌아서 보이는 곳으로 감
  - 가져갈 UI 는 보안관이 실제로 쓰고 있는 진짜 UI 중 가장 중요한 것 (가짜는 거들떠보지 않음)
  - 부하는 보안관의 상황을 보고 고름 (거치대를 쓰면 도둑, UI 를 많이 들고 있으면 광부)
  - 에너지탄은 날아가는 시간 동안 보안관이 갈 곳을 노리고, 쏘기 직전에 조준을 고정"""
import math
import random
import game_world
import camera
import fx
import shadow
import sound
import juice
from pico2d import load_image
from body import Body
from bullet import Bullet
from ui_item import UIItem
from enemy import Enemy
from boss_attacks import BossBullet, EnergyBall, PulledUI
from config import (CHAR_SCALE, PLAYER_SPEED, BOSS_HP, BOSS_SCALE, BOSS_RANGE, BOSS_BULLET_SPEED,
                    BOSS_DROP_CHANCE, BOSS_PHASE_UI_CHANCE, BOSS_PULL_RANGE, BOSS_BLAST_SPEED, BOSS_MAX_MINIONS)

S = BOSS_SCALE
MUZZLE = (58, 70)          # 쌍권총 총구: 몸 중심에서 가로, 발에서 높이 (사격 그림의 불꽃 자리)
HAND = (62, 74)            # 에너지탄·마법이 나오는 손
SHOT_FRAMES = (13, 23, 33, 40)   # 사격 그림에서 총구 불꽃이 튀는 장면 (연사 4발)
PULL_FRAME = 20            # 마법: 소용돌이가 다 커져 UI 를 끌어당기는 장면
CATCH_FRAME = 32           # 마법: UI 가 손에 빨려 들어가 번쩍이는 장면
WHISTLE_FRAME = 30         # 휘파람: 손가락으로 가리키는 장면 (이때 부하가 나타남)
BLAST_FROM = (13, 49)      # 기 모으기 반복 중 이 장면에서 에너지파 발사 그림으로 이어짐
BLAST_FIRE = 41            # 에너지파: 손에서 에너지탄이 떠나는 장면
END_FROM = 5               # 에너지파가 끝나면 기를 거두는 그림의 이 장면부터 이어서 일어섬
VALUE = {'hp': 5, 'crosshair': 4, 'ammo': 3, 'minimap': 2, 'score': 1}   # 빼앗을 UI 우선순위
ACTION_SPEED = {'shoot': 1.5, 'magic': 1.2, 'whistle': 1.3, 'charge_start': 1.0, 'charge': 1.0,
                'energy_blast': 1.6, 'charge_end': 1.2, 'death': 1.0}
PATTERN_NAME = {'shoot': '쌍권총 연사', 'magic': 'UI 강탈', 'whistle': '부하 소환', 'blast': '붉은 에너지탄'}


class Boss(Enemy):
    who = 'boss'
    max_hp = BOSS_HP
    points = 2000
    CORPSE_TIME = 1e9          # 쓰러진 채로 남음
    summon_spots = []          # 부하를 부를 자리 (play_mode 가 채워 줌)
    on_summon = None           # 부하를 맵에 넣을 함수 (종류, x, y), play_mode 가 채워 줌
    on_phase = None            # 페이즈가 바뀔 때 부를 함수 (새 페이즈)
    on_steal = None            # UI 를 빼앗았을 때 (UI)
    on_drop_stolen = None      # 빼앗은 UI 를 떨어뜨렸을 때 (UI)
    show_phase = staticmethod(lambda: False)   # 보스 페이즈 표시기가 켜져 있는지, play_mode 가 채워 줌
    aim_mark = None
    DEATH_SOUND = 'boss_death'
    KNOCK_MUL = 0.35           # 덩치가 커서 덜 밀림
    KILL_SHAKE = False         # 쓰러질 때는 die() 에서 길게 크게 흔듦
    STEP_GAP = 0.42            # 덩치가 커서 발걸음이 느림
    charge_ch = -1             # 기 모으는 소리가 나는 채널

    def __init__(self, x, y):
        super().__init__(x, y)
        self.state = 'intro'
        self.facing = 'down'
        self.phase = 1
        self.stolen = []               # 빼앗아 간 UI (머리 위에서 빙빙 돔)
        self.cool = {'shoot': 2.2, 'magic': 4.0, 'whistle': 3.0, 'blast': 2.5, 'dodge': 0.0}
        self.strafe = random.choice((-1, 1))
        self.strafe_t = 2.0
        self.replan = 0.0
        self.shots = 0                 # 이번 연사에서 쏜 발 수
        self.pull_target = None        # 끌어당길 UI
        self.pull_from = None
        self.pulled = False
        self.summoned = False
        self.charge_left = 0.0
        self.aim = None                # 에너지탄 조준점
        self.aim_locked = False
        self.fired = False
        self.dodge_v = (0.0, 0.0)
        self.pv = (0.0, 0.0)           # 보안관 움직임 (부드럽게 추정한 속도)
        self.prev_p = None
        self.minions = []
        self.next_action = 'shoot'     # 페이즈 표시기에 보일 다음 패턴

    # ---------- 공통 ----------
    def sprite_scale(self):
        return CHAR_SCALE * S

    def hit_by_point(self, px, py):
        return abs(px - self.x) < 26 and self.y - 4 <= py <= self.y + 100

    def hand(self):
        side = 1 if self.facing != 'left' else -1
        return self.x + HAND[0] * side, self.y + HAND[1]

    def face_player(self):
        self.facing = 'right' if self.target.x >= self.x else 'left'

    def dist_to_player(self):
        return math.hypot(self.target.x - self.x, self.target.y - self.y)

    def screen_dist(self):
        """화면 비율로 잰 거리: 위아래는 화면이 좁으니 1.8배로 침 (300 이면 화면 가장자리 안쪽)"""
        dy = self.y - self.target.y
        return math.hypot(self.target.x - self.x, dy * (2.6 if dy > 0 else 1.8))   # 위쪽은 머리까지 보여야 해서 더 좁게

    def on_screen(self):
        """보안관 화면에 두목이 보이는지 (화면 밖에서 쏘는 반칙은 하지 않음)"""
        m = 20
        return camera.x + m <= self.x <= camera.x + camera.VIEW_W - m and \
            camera.y <= self.y and self.y + 100 <= camera.y + camera.VIEW_H

    def sees_player(self):
        tg = self.target
        return Body.collision is None or Body.collision.line_clear(self.x, self.y + 30, tg.x, tg.y + 30)

    def phase_for_hp(self):
        r = self.hp / self.max_hp
        return 1 if r > 2 / 3 else 2 if r > 1 / 3 else 3

    def track_player(self, dt):
        """보안관의 움직임을 부드럽게 추정 (앞질러 쏘기용)"""
        tg = self.target
        if self.prev_p is not None and dt > 0:
            vx, vy = (tg.x - self.prev_p[0]) / dt, (tg.y - self.prev_p[1]) / dt
            if math.hypot(vx, vy) > PLAYER_SPEED * 4:      # 순간 이동(대시 시작 등)은 무시
                vx, vy = self.pv
            k = min(1.0, dt * 6)
            self.pv = (self.pv[0] + (vx - self.pv[0]) * k, self.pv[1] + (vy - self.pv[1]) * k)
        self.prev_p = (tg.x, tg.y)

    def predict(self, sx, sy, speed):
        """(sx, sy) 에서 speed 로 쏜 것이 닿을 때 보안관이 있을 곳 (벽 안이면 지금 자리)"""
        tg = self.target
        t = math.hypot(tg.x - sx, tg.y - sy) / speed
        for _ in range(2):                              # 날아가는 동안 움직인 만큼 다시 계산
            px, py = tg.x + self.pv[0] * t, tg.y + self.pv[1] * t
            t = math.hypot(px - sx, py - sy) / speed
        px, py = tg.x + self.pv[0] * t, tg.y + self.pv[1] * t
        if self.blocked(px, py):
            return tg.x, tg.y
        return px, py

    # ---------- 피격 ----------
    def take_hit(self, damage):
        if not self.alive or self.state == 'intro':
            return
        self.roll_phase_ui()
        self.hp -= damage
        self.flash_t = 0.12
        if self.hp <= 0:
            self.juice_hit(True)
            self.die()
            return
        self.juice_hit(False)
        chance = BOSS_DROP_CHANCE * (5 if damage >= 30 else 1)     # 던진 UI 에 맞으면 훨씬 잘 떨어뜨림
        if self.stolen and random.random() < chance:
            self.drop_one()
        new = self.phase_for_hp()
        if new != self.phase:
            self.phase = new
            self.cool['whistle'] = 0.5 if new == 2 else 8.0      # 새 페이즈의 기술을 곧바로 보여 줌
            self.cool['blast'] = 0.5 if new == 3 else self.cool['blast']
            if Boss.on_phase:
                Boss.on_phase(new)

    def roll_phase_ui(self):
        if 'boss_phase' in Enemy.drop_pool and random.random() < BOSS_PHASE_UI_CHANCE:
            Enemy.drop_pool.remove('boss_phase')
            if Enemy.on_drop:
                Enemy.on_drop('boss_phase', self.x, self.y)

    def drop_one(self, item=None):
        item = item or self.stolen.pop(random.randrange(len(self.stolen)))
        if item in self.stolen:
            self.stolen.remove(item)
        a = random.uniform(0, math.tau)
        for r in (70, 50, 30, 0):
            x, y = self.x + math.cos(a) * r, self.y + math.sin(a) * r * 0.6
            if not self.blocked(x, y):
                break
        item.owner = 'floor'
        item.x, item.y = x, y
        if Boss.on_drop_stolen:
            Boss.on_drop_stolen(item)

    def die(self):
        fx.shake(12, 1.6)                                 # 두목이 쓰러짐: 길게 흔들리며 천천히
        fx.slowmo(0.3, 1.3)
        for item in list(self.stolen):                    # 빼앗은 UI 는 모두 흩뿌림
            self.drop_one(item)
        self.pull_target = None
        super().die()

    # ---------- 고르기 ----------
    def stealable(self):
        """끌어당길 수 있는 UI: 보안관 손이나 거치대 위의 진짜 내 UI 중, 마법이 닿고 벽에 가리지 않는 것"""
        out = []
        for it in UIItem.all:
            if it.is_fake or it.is_enemy_ui or it.owner not in ('player', 'pedestal'):
                continue
            x, y = (self.target.x, self.target.y) if it.owner == 'player' else (it.x, it.y)
            if math.hypot(x - self.x, y - self.y) > BOSS_PULL_RANGE:
                continue
            if Body.collision and not Body.collision.line_clear(self.x, self.y + 30, x, y + 30):
                continue
            out.append(it)
        return out

    def best_steal(self):
        """가장 아끼는 UI: 중요한 종류 먼저, 같으면 손에 든 것(곧 쓰는 것) 먼저"""
        c = self.stealable()
        if not c:
            return None
        return max(c, key=lambda it: (VALUE.get(it.kind, 0), it.owner == 'player'))

    def alive_minions(self):
        self.minions = [m for m in self.minions if m.alive and m in Enemy.group]
        return self.minions

    def choose_minions(self):
        """보안관의 상황을 보고 부를 부하를 고름"""
        room = BOSS_MAX_MINIONS - len(self.alive_minions())
        if room <= 0:
            return []
        kinds = [m.who for m in self.minions]
        want = []
        uses_pedestal = any(p.item is not None and not p.item.is_fake for p in Body.pedestals)
        held = sum(1 for h in self.target.hands if h is not None)
        if (uses_pedestal or held) and 'thief' not in kinds:
            want.append('thief')                      # UI 를 맡겨 두었거나 들고 있으면 훔쳐 가게
        if (uses_pedestal or held >= 2) and 'miner' not in kinds:
            want.append('miner')                      # 지키는 UI 를 다이너마이트로
        if self.phase == 2 and 'peddler' not in kinds and random.random() < 0.6:
            want.append('peddler')                    # 가짜 UI 로 정보를 흐림
        want += ['grunt'] * 2                         # 남는 자리는 갱단원이 보안관을 몰아붙임
        return want[:min(room, 3)]

    def plan(self):
        """지금 할 수 있는 기술 중 하나. 없으면 None (돌며 기다림)"""
        sees = self.sees_player() and self.on_screen()
        if self.phase >= 3 and self.cool['blast'] <= 0 and sees:
            return 'blast'
        if self.phase >= 2 and self.cool['whistle'] <= 0 and self.on_screen() and self.choose_minions():
            return 'whistle'
        if self.cool['magic'] <= 0 and self.on_screen() and self.best_steal() is not None:
            return 'magic'
        if self.cool['shoot'] <= 0 and sees:
            return 'shoot'
        return None

    def upcoming(self):
        """페이즈 표시기에 보일 다음 패턴과 남은 시간"""
        opts = [('shoot', self.cool['shoot'])]
        if self.best_steal() is not None:              # 빼앗을 UI 가 있을 때만 강탈 예고
            opts.append(('magic', self.cool['magic']))
        if self.phase >= 2:
            opts.append(('whistle', self.cool['whistle']))
        if self.phase >= 3:
            opts.append(('blast', self.cool['blast']))
        if self.state in ('magic', 'whistle', 'shoot'):
            return self.state, 0.0
        if self.state in ('charge_start', 'charge', 'energy_blast'):
            return 'blast', 0.0
        name, t = min(opts, key=lambda o: (o[1], -['shoot', 'magic', 'whistle', 'blast'].index(o[0])))
        return name, max(0.0, t)

    # ---------- 움직임 ----------
    def incoming_bullet(self):
        """곧 몸에 맞을 보안관 총알이 있으면 그 총알"""
        for b in Bullet.live:
            rx, ry = self.x - b.x, (self.y + 50) - b.y
            v = math.hypot(b.vx, b.vy) or 1
            along = (rx * b.vx + ry * b.vy) / v
            if 0 < along < v * 0.3:                       # 0.3초 안에 닿을 거리
                side = abs(rx * b.vy - ry * b.vx) / v
                if side < 30:
                    return b
        return None

    def start_dodge(self, b):
        v = math.hypot(b.vx, b.vy) or 1
        nx, ny = -b.vy / v, b.vx / v                      # 총알이 오는 방향의 옆
        if (self.x - b.x) * nx + (self.y - b.y) * ny < 0:
            nx, ny = -nx, -ny                             # 이미 치우친 쪽으로 더 비켜섬
        if self.blocked(self.x + nx * 60, self.y + ny * 60):
            nx, ny = -nx, -ny
        self.dodge_v = (nx * PLAYER_SPEED * 2.6, ny * PLAYER_SPEED * 2.6)
        self.cool['dodge'] = 2.4 if self.phase < 3 else 1.6
        self.set_state('dodge')
        sound.play_at('boss_dodge', self.x, self.y)

    def dodge(self, dt):
        self.moving = self.try_move(self.dodge_v[0] * dt, self.dodge_v[1] * dt)
        self.face_toward(*self.dodge_v)
        if self.t >= 0.18:
            self.set_state('move')

    def move(self, dt):
        """보안관과 BOSS_RANGE 를 두고 옆으로 돌며, 안 보이면 길찾기로 보이는 곳까지"""
        tg = self.target
        if not self.sees_player():
            self.replan -= dt
            if self.replan <= 0 or not self.path:
                self.go_to(tg.x, tg.y)
                self.replan = 0.5
            self.follow_path(dt, PLAYER_SPEED)
            return
        self.path = []
        dx, dy = tg.x - self.x, tg.y - self.y
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        want = BOSS_RANGE + (30 if self.phase >= 3 else 0)
        radial = max(-1.0, min(1.0, (self.screen_dist() - want) / 120))   # 멀면 다가가고 가까우면 물러남 (화면 안에 머묾)
        self.strafe_t -= dt
        if self.strafe_t <= 0:
            self.strafe = -self.strafe if random.random() < 0.6 else self.strafe
            self.strafe_t = random.uniform(1.5, 3.2)
        tx, ty = -uy * self.strafe, ux * self.strafe
        mx, my = ux * radial + tx * (1 - abs(radial) * 0.5), uy * radial + ty * (1 - abs(radial) * 0.5)
        n = math.hypot(mx, my) or 1
        v = PLAYER_SPEED * (0.8 if self.phase < 3 else 0.95) * (0.5 if self.slow_t > 0 else 1)
        step_x, step_y = mx / n * v * dt, my / n * v * dt
        if self.blocked(self.x + step_x * 8, self.y + step_y * 8):     # 앞이 막히면 반대로 돎 (구석에 몰리지 않게)
            self.strafe = -self.strafe
            self.strafe_t = random.uniform(1.0, 2.0)
        self.moving = self.try_move(step_x, step_y)
        if self.moving:
            self.face_toward(step_x, step_y)
        else:
            self.face_player()

    # ---------- 기술 ----------
    def start(self, action):
        self.face_player()
        self.moving = False
        self.path = []
        if action == 'shoot':
            self.shots = 0
            self.set_state('shoot')
        elif action == 'magic':
            self.pull_target = self.best_steal()
            self.pulled = False
            self.set_state('magic')
            sound.play_at('magic', self.x, self.y)
        elif action == 'whistle':
            self.summoned = False
            self.set_state('whistle')
        elif action == 'blast':
            self.fired = False
            self.aim_locked = False
            self.charge_left = 1.6 if self.hp > self.max_hp * 0.15 else 1.1    # 막바지엔 더 빨리
            self.set_state('charge_start')
            self.charge_ch = sound.play_at('charge', self.x, self.y)       # 기 모으는 소리 (쏘는 순간 끊음)

    def anim_frame(self, name):
        return self.sprites[name].frame_at(self.t * ACTION_SPEED[name])

    def anim_done(self, name, offset=0.0):
        return self.sprites[name].finished(self.t * ACTION_SPEED[name] + offset)

    def do_shoot(self):
        """연사: 불꽃 장면마다 한 발. 1·3발은 갈 곳을 앞질러, 2·4발은 지금 자리를 노림"""
        self.face_player()
        f = self.anim_frame('shoot')
        while self.shots < len(SHOT_FRAMES) and f >= SHOT_FRAMES[self.shots]:
            side = 1 if self.facing == 'right' else -1
            gx, gy = self.x + MUZZLE[0] * side, self.y + MUZZLE[1]
            tg = self.target
            if self.shots % 2 == 0:
                tx, ty = self.predict(gx, self.y, BOSS_BULLET_SPEED)
            else:
                tx, ty = tg.x, tg.y
            spread = random.uniform(-0.04, 0.04)
            angle = math.atan2(ty + 45 - gy, tx - gx) + spread
            game_world.add_object(BossBullet(gx, gy, angle, MUZZLE[1]), 1)
            sound.play_at('boss_shot', gx, gy)
            self.shots += 1
        if self.anim_done('shoot'):
            self.cool['shoot'] = random.uniform(1.4, 2.0) if self.phase < 3 else random.uniform(0.9, 1.3)
            self.set_state('move')

    def do_magic(self):
        f = self.anim_frame('magic')
        it = self.pull_target
        if not self.pulled and f >= PULL_FRAME:
            self.pulled = True
            if it is None or it not in self.stealable():     # 그새 멀리 달아났거나 숨김 → 실패
                self.pull_target = None
            else:
                x, y = (self.target.x, self.target.y + 40) if it.owner == 'player' else (it.x, it.y + 30)
                if it.owner == 'player':
                    self.target.hands[self.target.hands.index(it)] = None
                else:
                    for p in Body.pedestals:
                        if p.item is it:
                            p.take()
                it.owner = 'enemy'
                game_world.add_object(PulledUI(it, x, y, self), 1)
        if self.pulled and self.pull_target is not None and f >= CATCH_FRAME:
            self.stolen.append(self.pull_target)
            if Boss.on_steal:
                Boss.on_steal(self.pull_target)
            self.pull_target = None
        if self.anim_done('magic'):
            if self.pull_target is not None:
                self.stolen.append(self.pull_target)
                self.pull_target = None
            self.cool['magic'] = random.uniform(8, 11) if self.phase == 1 else random.uniform(15, 20)
            self.set_state('move')

    def do_whistle(self):
        if not self.summoned and self.anim_frame('whistle') >= WHISTLE_FRAME:
            self.summoned = True
            sound.play_at('whistle', self.x, self.y)
            tg = self.target
            spots = sorted(self.summon_spots, key=lambda s: -math.hypot(s[0] - tg.x, s[1] - tg.y))
            spots = spots[:5]
            random.shuffle(spots)
            for kind, (x, y) in zip(self.choose_minions(), spots):
                if Boss.on_summon:
                    m = Boss.on_summon(kind, x, y)
                    if m is not None:
                        self.minions.append(m)
        if self.anim_done('whistle'):
            self.cool['whistle'] = random.uniform(13, 16) if self.phase == 2 else random.uniform(22, 26)
            self.set_state('move')

    def update_aim(self):
        """기를 모으는 동안 보안관이 갈 곳을 계속 노리다가, 쏘기 직전에 고정"""
        if self.aim_locked:
            return
        hx, hy = self.hand()
        self.aim = self.predict(hx, self.y, BOSS_BLAST_SPEED)

    def do_charge(self, dt):
        self.face_player()
        if self.state == 'charge_start':
            self.update_aim()
            if self.anim_done('charge_start'):
                self.set_state('charge')
            return
        if self.state == 'charge':
            fx.rumble(1.0 + 2.5 * max(0.0, 1 - self.charge_left / 1.6))    # 기가 모일수록 화면이 떨림
            self.charge_left -= dt
            if self.charge_left < 0.35:
                self.aim_locked = True                     # 마지막 순간은 조준 고정 (피할 틈)
            self.update_aim()
            f = self.anim_frame('charge')
            if self.charge_left <= 0 and f in BLAST_FROM:
                self.aim_locked = True
                self.set_state('energy_blast')
            return
        if self.state == 'energy_blast':
            if not self.fired and self.anim_frame('energy_blast') >= BLAST_FIRE:
                self.fired = True
                hx, hy = self.hand()
                ax, ay = self.aim
                angle = math.atan2(ay - self.y, ax - hx)
                game_world.add_object(EnergyBall(hx, self.y, HAND[1], angle), 1)
                fx.shake(10, 0.45)
                sound.stop(self.charge_ch, 'charge')
                sound.play_at('blast_fire', hx, self.y)
            if self.anim_done('energy_blast'):
                self.set_state('charge_end')
            return
        if self.state == 'charge_end':
            if self.anim_done('charge_end', END_FROM / 24):
                self.cool['blast'] = random.uniform(6.5, 8.5) if self.hp > self.max_hp * 0.15 else random.uniform(4.5, 6)
                self.aim = None
                self.set_state('move')

    # ---------- 생각 ----------
    def think(self, dt):
        if self.target is None:
            return
        self.track_player(dt)
        for k in self.cool:
            self.cool[k] = max(0.0, self.cool[k] - dt)
        self.next_action = self.upcoming()
        if self.state == 'intro':
            self.facing = 'down'
            if self.t > 1.6:
                self.set_state('move')
            return
        if self.state == 'dodge':
            self.dodge(dt)
            return
        if self.state == 'shoot':
            self.do_shoot()
            return
        if self.state == 'magic':
            self.do_magic()
            return
        if self.state == 'whistle':
            self.do_whistle()
            return
        if self.state in ('charge_start', 'charge', 'energy_blast', 'charge_end'):
            self.do_charge(dt)
            return
        if self.target.hp <= 0:
            self.moving = False
            return
        b = self.incoming_bullet() if self.cool['dodge'] <= 0 else None
        if b is not None and random.random() < (0.55 if self.phase == 1 else 0.75):
            self.start_dodge(b)
            return
        elif b is not None:
            self.cool['dodge'] = 0.6                      # 못 피했으면 잠깐 뒤에 다시 판단
        action = self.plan()
        if action:
            self.start(action)
            return
        self.move(dt)

    @property
    def winding_up(self):
        """공격을 준비하는 순간 (적 경보등 UI 가 알려 줌)"""
        if self.state == 'shoot':
            return self.shots == 0
        if self.state == 'magic':
            return not self.pulled
        return self.state in ('charge_start', 'charge')

    # ---------- 그리기 ----------
    def sheet(self):
        if self.state == 'dead':
            return self.sprites['death'], self.facing == 'left'
        if self.state in ('shoot', 'magic', 'whistle', 'charge_start', 'charge', 'energy_blast', 'charge_end'):
            return self.sprites[self.state], self.facing == 'left'
        return super().sheet()

    def frame(self, sheet):
        if self.state == 'dead':
            return sheet.frame_at(self.t)
        if self.state in ACTION_SPEED:
            off = END_FROM / 24 if self.state == 'charge_end' else 0.0
            return sheet.frame_at(self.t * ACTION_SPEED[self.state] + off)
        if self.state == 'intro':
            return 0
        return sheet.frame_at(self.t * 1.3) if self.moving else 0

    def draw(self):
        if self.aim is not None and self.state in ('charge_start', 'charge', 'energy_blast') \
                and not self.fired and Boss.show_phase():
            self.draw_aim()
        sx, sy = camera.to_screen(self.x, self.y)
        sheet, flip = self.sheet()
        if self.state != 'dead':
            shadow.draw(sx, sy + 2, 60 * camera.Z)
        soft = self.flash_t > 0 and not (juice.FLASH and juice.can_flash())   # 흰 번쩍임을 못 쓰면 예전처럼 반투명
        if soft:
            sheet.image.opacify(0.45)
        frame = self.frame(sheet)
        sheet.draw(frame, sx, sy, self.sprite_scale() * camera.Z, flip)
        if soft:
            sheet.image.opacify(1.0)
        self.draw_white(sheet, frame, sx, sy, self.sprite_scale() * camera.Z, flip)
        top = sy + 104 * camera.Z
        for i, it in enumerate(self.stolen):              # 빼앗은 UI 가 머리 위에서 빙빙 돔
            a = self.t * 1.6 + i * math.tau / len(self.stolen)
            ox = math.cos(a) * 34 * camera.Z
            oy = math.sin(a) * 10 * camera.Z
            it.draw_at(sx + ox, top + oy, ground=False)
        if self.stolen:
            top += 60 * camera.Z
        if self.alive and Enemy.show_hp():
            top = self.draw_hp_bar(sx, top)
        if self.alive and self.winding_up and Enemy.show_alarm():
            self.draw_alarm(sx, top)

    def draw_aim(self):
        """보스 페이즈 표시기가 있으면: 에너지탄이 날아갈 길과 떨어질 곳이 미리 보임"""
        if Boss.aim_mark is None:
            Boss.aim_mark = load_image('resources/effect/boss_aim.png')
        hx, hy = self.hand()
        ax, ay = self.aim
        x0, y0 = camera.to_screen(hx, self.y + HAND[1])
        x1, y1 = camera.to_screen(ax, ay)
        n = int(math.hypot(x1 - x0, y1 - y0) / 26)
        blink = 1.0 if self.aim_locked else 0.6
        for i in range(1, n):
            u = i / n
            Boss.aim_mark.opacify(blink * (0.35 + 0.4 * (int(self.t * 10 + i) % 2)))
            Boss.aim_mark.draw(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, 10, 6)
        Boss.aim_mark.opacify(blink)
        r = 95 * camera.Z
        Boss.aim_mark.draw(x1, y1, r * 2, r)
        Boss.aim_mark.opacify(1.0)
