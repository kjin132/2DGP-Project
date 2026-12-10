import math
import random
from pico2d import *
import game_framework
import fx
import game_world
import camera
import sheriff_sprites
import sheriff_aim
import shadow
import sound
import juice
from bullet import Bullet
from thrown_ui import ThrownUI
from body import Body
from config import (CHAR_SCALE, PLAYER_SPEED, WALK_CADENCE, DASH_TIME, DASH_SPEED, DASH_COOLDOWN,
                    MAX_AMMO, RELOAD_TIME, FIRE_INTERVAL, PICK_RANGE, MAX_HP, HURT_INVINCIBLE,
                    WEIGHT_SPEED, EAT_AMOUNT, HURT_DROP_CHANCE)

GUN_HEIGHT = 56        # 발에서 총구까지 높이 (화면 px)
# 사격: 몸은 마우스 쪽으로 32방향 중 가장 가까운 그림(턴테이블 영상에서 뽑음),
# 불꽃·연기는 옆 사격 그림에서 떼어 낸 것을 총알이 나가는 각도로 돌려 총구에 그림
SHOT_FX_FIRST = 9      # 옆 사격 그림에서 총구 불꽃이 처음 나오는 장면 (그 앞은 총을 드는 동작이라 건너뜀)
SHOT_SPEED = 2.0       # 불꽃·연기 재생 배속
SHOT_TIME = (sheriff_aim.FX_FRAMES - SHOT_FX_FIRST) / 24 / SHOT_SPEED   # 사격 동작 길이 (약 0.46초)
RECOIL = 3.0           # 쏜 순간 몸이 뒤로 밀리는 거리 (화면 px, 금방 돌아옴)
ARM_MAX = math.radians(70)   # 팔을 돌리는 한도 (그 밖은 이 각도까지만, 총알도 총신 방향 그대로)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi

MOVE_KEYS = {SDLK_w: (0, 1), SDLK_s: (0, -1), SDLK_a: (-1, 0), SDLK_d: (1, 0)}

# 제자리에서 하는 동작과 재생 배속. 이 동작들이 끝날 때까지는 걸을 수 없음 (사격은 따로, SHOT_TIME 동안)
ACTIONS = {'pickup': 1.6, 'eat': 2.4, 'throw': 2.2}
EAT_FRAME = 24         # 먹기: 손이 입에 닿는 장면 (이때 UI 가 사라지고 체력이 바뀜)
DEATH_SPEED = 1.5      # 쓰러지는 동작 재생 배속 (약 1.8초)
FALL_FRAME = 33        # 쓰러지는 동작에서 몸이 땅에 부딪혀 흙먼지가 이는 장면 ('쿵' 소리)
THROW_FRAME = 12       # 던지기: 팔을 앞으로 뻗어 손에서 놓는 장면 (이때 UI 가 날아감)
# 앞·뒤 던지기 시트: (재생 배속, 손에서 놓는 장면, 뻗은 손의 가로 위치)
# 두 시트 모두 22번 장면에서 팔을 뻗음. 뒤 던지기는 82장으로 길어서 더 빠르게 재생해 길이를 맞춤
THROW_VIEWS = {'down': ('throw_front', 2.4, 22, -26), 'up': ('throw_back', 3.2, 22, -41)}


class Player(Body):
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.sprites = sheriff_sprites.load()
        self.held = set()             # 눌려 있는 이동 키
        self.facing = 'down'          # down / up / left / right
        self.state = 'idle'           # idle / walk / dash
        self.t = 0.0                  # 현재 애니메이션 재생 시간
        self.dash_dir = (1, 0)
        self.dash_cool = 0.0
        self.invincible = False
        self.aim_x, self.aim_y = x + 100, y       # 마우스가 가리키는 월드 좌표
        self.ammo = MAX_AMMO
        self.reload_t = 0.0                       # 0 보다 크면 재장전 중
        self.fire_cool = 0.0
        self.hp = MAX_HP
        self.hands = [None, None]                 # 손 슬롯 2칸
        self.selected = 0                         # 1/2 키로 고른 슬롯
        self.hurt_t = 0.0                         # 0 보다 크면 맞은 직후 무적
        self.walk_t = 0.0                         # 걷기 동작이 돈 횟수 (움직인 거리에 비례)
        self.using = None                         # 먹거나 던지려고 손에 쥔 UI (동작 중간에 실제로 쓰임)
        self.aim_dir = 0                          # 사격 때 몸 방향 (32방향 번호)
        self.shot_angle = 0.0                     # 마지막 총알이 나간 각도 (라디안)
        self.arm_turn = None                      # 사격 때 팔을 돌린 각도 (팔을 돌리지 않는 방향이면 None)
        self.fell = False                         # 쓰러질 때 땅에 닿는 '쿵' 소리를 냈는지

    # ---------- 입력 ----------
    def handle_event(self, e):
        if self.state == 'dead':                  # 쓰러지면 눌려 있던 키도 놓은 것으로
            self.held.clear()
            return
        if e.type == SDL_KEYDOWN and e.key in MOVE_KEYS:
            self.held.add(e.key)
        elif e.type == SDL_KEYUP and e.key in MOVE_KEYS:
            self.held.discard(e.key)
        elif e.type == SDL_KEYDOWN and e.key == SDLK_SPACE:
            self.start_dash()
        elif e.type == SDL_KEYDOWN and e.key == SDLK_r:
            self.start_reload()
        elif e.type == SDL_KEYDOWN and e.key in (SDLK_1, SDLK_2):
            slot = 0 if e.key == SDLK_1 else 1
            if slot != self.selected:
                sound.play('slot')
            self.selected = slot
        elif e.type == SDL_KEYDOWN and e.key == SDLK_e:
            self.interact()
        elif e.type == SDL_KEYDOWN and e.key == SDLK_f:
            self.eat()
        elif e.type == SDL_KEYDOWN and e.key == SDLK_q:
            self.throw()

    # ---------- UI 줍기 / 내려놓기 ----------
    items = []          # 맵의 UI 목록, play_mode 가 채워 줌
    on_receive = None   # UI 가 손에 들어올 때마다 부를 함수, play_mode 가 채워 줌

    def nearest(self, objs, cond):
        best, bd = None, PICK_RANGE
        for o in objs:
            if cond(o):
                d = math.hypot(o.x - self.x, o.y - self.y)
                if d < bd:
                    best, bd = o, d
        return best

    def interaction_target(self):
        """E 키를 누르면 할 일과 대상 (PRD 2.1 판정 순서)
        1 바닥 UI 줍기 → 2 거치대의 UI 줍기 → 3 빈 거치대에 설치 → 4 내려놓기"""
        item = self.nearest(Player.items, lambda o: o.owner == 'floor')
        if item:
            return 'pickup', item
        ped = self.nearest(Body.pedestals, lambda p: p.item is not None)
        if ped:
            return 'take', ped
        ped = self.nearest(Body.pedestals, lambda p: p.item is None)
        if ped and self.hands[self.selected]:
            return 'install', ped
        if self.hands[self.selected]:
            return 'drop', None
        return None, None

    def busy(self):
        """대시나 줍기·먹기·던지기 동작 중, 또는 쓰러짐 (다른 동작을 시작할 수 없음)"""
        return self.state in ('dash', 'pickup', 'eat', 'throw', 'dead')

    def interact(self):
        if self.busy():
            return
        action, target = self.interaction_target()
        if action == 'pickup':
            self.pick_up(target)
        elif action == 'take':
            self.take_from(target)
        elif action == 'install':
            target.place(self.hands[self.selected])
            self.hands[self.selected] = None
        elif action == 'drop':
            self.put_down(self.hands[self.selected], self.x, self.y)
            self.hands[self.selected] = None
        if action:
            sound.play({'pickup': 'pickup', 'take': 'pickup', 'install': 'install', 'drop': 'drop'}[action])
            self.set_state('pickup')

    def pick_up(self, item):
        """빈 슬롯에 넣음. 손이 꽉 차 있으면 선택한 슬롯의 UI 와 바꾸고, 들고 있던 것은 그 자리에 떨어뜨림"""
        if self.hands[self.selected] is None:
            slot = self.selected
        elif None in self.hands:
            slot = self.hands.index(None)
        else:
            slot = self.selected
            self.put_down(self.hands[slot], item.x, item.y)
        self.receive(item, slot)

    def take_from(self, ped):
        """거치대의 UI 를 손으로. 손이 꽉 차면 선택한 슬롯의 UI 를 대신 거치대에 올림"""
        item = ped.take()
        if self.hands[self.selected] is None:
            slot = self.selected
        elif None in self.hands:
            slot = self.hands.index(None)
        else:
            slot = self.selected
            ped.place(self.hands[slot])
        self.receive(item, slot)

    def receive(self, item, slot):
        """UI 를 손 슬롯에 넣고 on_receive 로 알려 줌 (적 UI 획득·도난 UI 회수 점수 등)"""
        item.owner = 'player'
        self.hands[slot] = item
        if Player.on_receive:
            Player.on_receive(item)

    def eat(self):
        """선택한 슬롯의 UI 먹기 (F): 먹는 동작을 시작하고, 손이 입에 닿는 순간 실제로 먹음"""
        item = self.hands[self.selected]
        if item is None or self.busy():
            return
        self.using = item
        if self.facing in ('up', 'down'):
            self.facing = 'right' if self.aim_x >= self.x else 'left'
        self.set_state('eat')

    def swallow(self):
        """내 UI 는 체력 회복, 적 UI·가짜 UI 는 체력 감소. 먹은 UI 는 사라짐.
        (먹는 도중 맞아서 UI 를 떨어뜨렸으면 아무 일도 없음)"""
        item, self.using = self.using, None
        if item is None or item not in self.hands:
            return
        sound.play('eat')
        if item.is_fake or item.is_enemy_ui:
            self.hp = max(0, self.hp - EAT_AMOUNT)
            if self.hp <= 0:
                self.fall()
            else:
                sound.play('hurt')
        else:
            self.hp = min(MAX_HP, self.hp + EAT_AMOUNT)
            sound.play('heal')
        self.hands[self.hands.index(item)] = None
        item.destroy()

    def throw(self):
        """선택한 슬롯의 UI 를 마우스 쪽으로 던짐 (Q): 던지는 동작을 시작하고, 팔을 뻗는 순간 날아감"""
        item = self.hands[self.selected]
        if item is None or self.busy():
            return
        self.using = item
        dx, dy = self.aim_x - self.x, self.aim_y - (self.y + GUN_HEIGHT)
        if abs(dy) > abs(dx):                      # 위·아래 45도 안쪽이면 뒷모습·앞모습으로 던짐
            self.facing = 'up' if dy > 0 else 'down'
        else:
            self.facing = 'right' if dx >= 0 else 'left'
        self.set_state('throw')

    def release(self):
        """손에서 놓는 순간: 그때 마우스가 가리키는 곳으로 날아감. 던진 UI 는 이 스테이지에서 사라짐"""
        item, self.using = self.using, None
        if item is None or item not in self.hands:
            return
        self.hands[self.hands.index(item)] = None
        item.destroy()
        sound.play('throw')
        if self.facing in THROW_VIEWS:                 # 뻗은 손 위치에서 출발
            hand = self.x + THROW_VIEWS[self.facing][3]
        else:
            hand = self.x + (36 if self.facing == 'right' else -36)
        game_world.add_object(ThrownUI(item, hand, self.y, self.aim_x, self.aim_y - GUN_HEIGHT), 1)

    def put_down(self, item, x, y):
        if self.blocked(x, y):            # 벽·건물 안이면 발밑에 놓음
            x, y = self.x, self.y
        item.owner = 'floor'
        item.x, item.y = x, y

    def set_aim(self, wx, wy):
        self.aim_x, self.aim_y = wx, wy

    def start_reload(self):
        if self.reload_t <= 0 and self.ammo < MAX_AMMO:
            self.reload_t = RELOAD_TIME
            sound.play('reload')

    def fire(self):
        if self.busy() or self.fire_cool > 0:
            return
        if self.reload_t > 0 or self.ammo <= 0:      # 장전 중이거나 탄이 없으면 공이만 '딸깍'
            sound.play('dry')
            self.start_reload()
            return
        # 마우스 쪽으로 몸을 돌림 (32방향 중 가장 가까운 그림). 조준 방향은 늘 몸 가운데(총 높이)에서 마우스를 본 방향 하나로 정함:
        # 총구나 어깨에서 본 각도를 쓰면 마우스가 몸 가까이 있을 때 각도가 크게 틀어져, 가까이 쏠 때만 팔이 이상하게 꺾였음
        dx, dy = self.aim_x - self.x, self.aim_y - (self.y + GUN_HEIGHT)
        if dx == 0 and dy == 0:
            dx = 1 if self.facing != 'left' else -1
        aim = math.atan2(dy, dx)
        n = sheriff_aim.DIRS
        self.aim_dir = round(aim / (2 * math.pi / n)) % n
        k = CHAR_SCALE * self.sprites['aim'].size
        arm = sheriff_aim.ARM.get(self.aim_dir)
        if arm:
            # 옆을 향한 그림: 팔을 어깨 축으로 돌려 총신을 조준 방향과 나란하게, 총알은 총구에서 총신 방향 그대로
            (px, py), beta, (mx, my) = arm
            ax, ay = self.x + px * k, self.y + py * k
            b0 = math.radians(beta)
            turn = max(-ARM_MAX, min(ARM_MAX, _wrap(aim - b0)))
            gx, gy = self.muzzle_after(ax, ay, mx, my, turn, k)
            angle = b0 + turn
            self.arm_turn = turn
        else:
            # 총이 화면 쪽·안쪽을 향한 그림(짧게 보임): 그 그림의 총구에서 조준 방향으로
            mx, my = sheriff_aim.MUZZLE[self.aim_dir]
            gx, gy = self.x + mx * k, self.y + my * k
            angle = aim
            self.arm_turn = None
        self.shot_angle = angle
        # 사격이 끝난 뒤 서 있을 방향 (대기·걷기 그림은 앞·뒤·옆 네 방향)
        if abs(dy) > abs(dx):
            self.facing = 'up' if dy > 0 else 'down'
        else:
            self.facing = 'right' if dx >= 0 else 'left'
        game_world.add_object(Bullet(gx, gy, angle), 1)
        sound.play('shot')
        if juice.CAMERA_KICK and juice.motion():           # 화면이 쏘는 반대쪽으로 살짝 밀렸다 돌아옴
            fx.kick(-math.cos(angle) * juice.KICK_PX, -math.sin(angle) * juice.KICK_PX, juice.KICK_TIME)
        self.ammo -= 1
        self.fire_cool = FIRE_INTERVAL
        self.state, self.t = 'shoot', 0.0     # 쏘면 그 자리에 서서 사격 동작 (끝나야 다시 걸음)
        if self.ammo == 0:
            self.start_reload()

    @staticmethod
    def muzzle_after(ax, ay, mx, my, turn, k):
        """어깨 (ax, ay) 를 축으로 팔을 turn 만큼 돌렸을 때 총구 위치 (mx, my 는 어깨 기준 그림 px)"""
        c, s = math.cos(turn), math.sin(turn)
        return ax + (mx * c - my * s) * k, ay + (mx * s + my * c) * k

    # ---------- 피격 ----------
    def take_hit(self, damage):
        """적에게 맞음. 대시 중이나 맞은 직후에는 무시. 실제로 맞았으면 True"""
        if self.invincible or self.hurt_t > 0 or self.hp <= 0:
            return False
        self.hp = max(0, self.hp - damage)
        self.hurt_t = HURT_INVINCIBLE
        if self.hp > 0:
            sound.play('hurt')
        low = 1 - min(1.0, self.hp / 60)                      # 체력이 낮을수록 세게 흔들림
        fx.shake(3 + damage * 0.15 + low * 5, 0.25 + low * 0.15)
        held = [i for i, h in enumerate(self.hands) if h is not None]
        if held and random.random() < HURT_DROP_CHANCE:      # 맞으면 가끔 UI 를 놓침
            i = random.choice(held)
            ox = random.choice((-1, 1)) * random.uniform(30, 50)
            self.put_down(self.hands[i], self.x + ox, self.y + random.uniform(-15, 15))
            self.hands[i] = None
        if self.hp <= 0:
            self.fall()
        return True

    def fall(self):
        """체력이 0: 그 자리에서 쓰러지는 동작 (그 뒤로는 아무 조작도 안 됨)"""
        self.held.clear()
        self.invincible = False
        self.hurt_t = 0.0                     # 쓰러지는 동안은 깜빡이지 않게
        self.set_state('dead')
        self.fell = False                     # 땅에 닿는 '쿵' 소리를 냈는지
        sound.play('death')

    def start_dash(self):
        if self.state in ('dash', 'dead') or self.dash_cool > 0:
            return
        dx, dy = self.move_dir()
        if not (dx or dy):                         # 서 있으면 바라보는 쪽으로
            dx, dy = {'right': (1, 0), 'left': (-1, 0), 'up': (0, 1), 'down': (0, -1)}[self.facing]
        n = math.hypot(dx, dy)
        self.dash_dir = (dx / n, dy / n)
        if dx:
            self.facing = 'right' if dx > 0 else 'left'
        self.set_state('dash')
        self.invincible = True
        sound.play('dash')

    def speed(self):
        """UI 를 많이 들수록 느려짐 (무게 패널티)"""
        n = sum(1 for h in self.hands if h is not None)
        return PLAYER_SPEED * WEIGHT_SPEED[n]

    def move_dir(self):
        dx = sum(MOVE_KEYS[k][0] for k in self.held)
        dy = sum(MOVE_KEYS[k][1] for k in self.held)
        return dx, dy

    def action_sheet(self):
        """제자리 동작의 시트: 던지기는 바라보는 쪽(앞·뒤·옆)에 따라 다르고, 나머지는 옆모습 (사격은 draw_shot)"""
        if self.state == 'throw' and self.facing in THROW_VIEWS:
            return self.sprites[THROW_VIEWS[self.facing][0]]
        return self.sprites[self.state]

    def action_speed(self):
        if self.state == 'throw' and self.facing in THROW_VIEWS:
            return THROW_VIEWS[self.facing][1]
        return ACTIONS[self.state]

    def release_frame(self):
        if self.facing in THROW_VIEWS:
            return THROW_VIEWS[self.facing][2]
        return THROW_FRAME

    def set_state(self, s):
        if s != self.state:
            self.state = s
            self.t = 0.0
            if s not in ('eat', 'throw'):
                self.using = None             # 대시로 끊으면 먹기·던지기는 없던 일

    # ---------- 갱신 ----------
    def update(self):
        dt = game_framework.frame_time
        self.t += dt
        self.dash_cool = max(0.0, self.dash_cool - dt)
        self.hurt_t = max(0.0, self.hurt_t - dt)
        self.fire_cool = max(0.0, self.fire_cool - dt)
        if self.reload_t > 0:
            self.reload_t -= dt
            if self.reload_t <= 0:
                self.ammo = MAX_AMMO
                sound.play('reload_done')
        if self.state == 'dead':                     # 쓰러진 뒤에는 동작만 재생
            death = self.sprites['death']
            if not self.fell and death.frame_at(self.t * DEATH_SPEED) >= FALL_FRAME:
                self.fell = True
                sound.play('fall')
            return
        if self.state == 'dash':
            self.try_move(self.dash_dir[0] * PLAYER_SPEED * DASH_SPEED * dt,
                          self.dash_dir[1] * PLAYER_SPEED * DASH_SPEED * dt)
            self.clamp_to_map()
            if self.t >= DASH_TIME:
                self.invincible = False
                self.dash_cool = DASH_COOLDOWN
                self.set_state('idle')
            return
        if self.state == 'shoot':                    # 사격 동작 동안은 제자리
            if self.t < SHOT_TIME:
                return
            self.set_state('idle')
        elif self.state in ACTIONS:                  # 줍기·먹기·던지기 동안은 제자리
            sheet, t = self.action_sheet(), self.t * self.action_speed()
            if self.using is not None:
                if self.state == 'eat' and sheet.frame_at(t) >= EAT_FRAME:
                    self.swallow()
                elif self.state == 'throw' and sheet.frame_at(t) >= self.release_frame():
                    self.release()
            if not sheet.finished(t):
                return
            self.set_state('idle')                   # 동작이 끝난 프레임부터 바로 다시 걸을 수 있음
        dx, dy = self.move_dir()
        if dx or dy:
            n = math.hypot(dx, dy)
            v = self.speed()
            self.try_move(dx / n * v * dt, dy / n * v * dt)
            before = self.walk_t
            self.walk_t += dt * WALK_CADENCE * v / PLAYER_SPEED   # 움직인 거리만큼 발걸음이 돎 (느려지면 발도 느리게)
            if int(self.walk_t * 2) != int(before * 2):           # 한 바퀴에 두 걸음: 발이 땅에 닿을 때마다 모래 밟는 소리
                sound.play('step')
            self.clamp_to_map()
            if dx:
                self.facing = 'right' if dx > 0 else 'left'
            else:
                self.facing = 'up' if dy > 0 else 'down'
            self.set_state('walk')
        else:
            self.set_state('idle')

    # ---------- 그리기 ----------
    def view(self):
        """facing 에 맞는 시트 접미사와 좌우 반전 여부"""
        if self.facing == 'up':
            return 'back', False
        if self.facing == 'down':
            return 'front', False
        return 'side', self.facing == 'left'

    def draw(self):
        if self.state != 'dead' and self.hurt_t > 0 and int(self.hurt_t * 16) % 2:    # 맞은 직후 깜빡임
            return
        sx, sy = camera.to_screen(self.x, self.y)
        if self.state != 'dead':
            shadow.draw(sx, sy + 2, 46 * camera.Z)
        scale = CHAR_SCALE * camera.Z
        suffix, flip = self.view()
        if self.state == 'dead':                     # 쓰러지는 동작 (끝나면 누운 마지막 장면 그대로)
            sheet = self.sprites['death']
            sheet.draw(sheet.frame_at(self.t * DEATH_SPEED), sx, sy, scale, self.facing == 'left')
            return
        if self.state == 'dash':                     # 대시는 옆모습 한 종류
            sheet, flip = self.sprites['dash'], self.facing == 'left'
            speed = sheet.duration / DASH_TIME          # 대시 한 번에 달리기 한 바퀴가 딱 돌도록
            sheet.draw(sheet.frame_at(self.t * speed), sx, sy, scale, flip)
            return
        if self.state == 'shoot':
            self.draw_shot(sx, sy, scale)
            return
        if self.state in ACTIONS:                    # 줍기·먹기는 옆모습, 던지기는 앞·뒤·옆
            sheet = self.action_sheet()
            sheet.draw(sheet.frame_at(self.t * self.action_speed()), sx, sy, scale, self.facing == 'left')
            return
        sheet = self.sprites[f'{self.state}_{suffix}']
        if self.state == 'walk':     # 시트마다 장 수가 달라도(24·28·32장) 한 바퀴 도는 시간은 같게
            frame = int(self.walk_t % 1.0 * sheet.frames)
        else:
            frame = sheet.frame_at(self.t)
        sheet.draw(frame, sx, sy, scale, flip)

    def draw_shot(self, sx, sy, scale):
        """사격: 마우스 쪽을 향한 몸 (+ 옆을 향하면 총신이 총알 방향과 일치하게 돌린 팔) + 총구 불꽃·연기.
        총이 몸에 가려지는 뒤쪽으로 쏠 때는 불꽃을 몸보다 먼저(뒤에) 그림"""
        body, fx_sheet = self.sprites['aim'], self.sprites['shot_fx']
        a = self.shot_angle
        k = 1.0 - min(1.0, self.t / 0.08)                     # 반동: 쏜 순간 뒤로 밀렸다가 돌아옴
        bx, by = sx - math.cos(a) * RECOIL * k * camera.Z, sy - math.sin(a) * RECOIL * k * camera.Z * 0.5
        sc = scale * body.size
        arm = sheriff_aim.ARM.get(self.aim_dir) if self.arm_turn is not None else None
        if arm:
            (px, py), _, (mx, my) = arm
            ax, ay = bx + px * sc, by + py * sc
            fx_x, fx_y = self.muzzle_after(ax, ay, mx, my, self.arm_turn, sc)
        else:
            mx, my = sheriff_aim.MUZZLE[self.aim_dir]
            fx_x, fx_y = bx + mx * sc, by + my * sc
        i = min(fx_sheet.frames - 1, SHOT_FX_FIRST + int(self.t * SHOT_SPEED * 24))
        left = math.cos(a) < 0                                # 왼쪽으로 쏠 때는 뒤집어서 연기가 위로 올라가게
        rot = a - math.pi if left else a

        def fx():
            fx_sheet.draw(i, fx_x, fx_y, scale, left, rot)
        behind = arm is None and math.sin(a) > 0.35
        if behind:
            fx()
        arm_back = arm and self.aim_dir in sheriff_aim.ARM_BEHIND   # 손이 몸 너머에 있는 방향은 팔을 몸 뒤에
        if arm_back:
            self.sprites['aim_arm'].draw(self.aim_dir, ax, ay, scale, False, self.arm_turn)
        body.draw(self.aim_dir, bx, by, scale)
        if arm and not arm_back:
            self.sprites['aim_arm'].draw(self.aim_dir, ax, ay, scale, False, self.arm_turn)
            self.sprites['aim_cap'].draw(self.aim_dir, ax, ay, scale)   # 둥근 어깨는 돌리지 않고 덮음 → 팔이 어깨에서 나오는 것처럼
        if not behind:
            fx()
