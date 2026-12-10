"""적 공통: 맵 위를 걷고, 맞으면 느려지고, 쓰러지면 가진 UI 를 떨어뜨린다 (PRD 2.5)"""
import math
import random
import game_framework
import fx
import game_world
import camera
import shadow
import enemy_sprites
import pathfind
import sound
import juice
from pico2d import load_image
from body import Body
from config import CHAR_SCALE, PLAYER_SPEED, ENEMY_SPEED_MUL, VIEW_ANGLE, HIT_SLOW_MUL, HIT_SLOW_TIME
from config import ENEMY_UI_DROP_CHANCE, SENSE_DIST, NOTICE_DIST


class Enemy(Body):
    who = None              # 스프라이트 묶음 이름 ('thief' / 'grunt')
    max_hp = 30
    target = None           # 쫓을 대상(보안관), play_mode 가 채워 줌
    group = []              # 살아 있는 적 목록 (총알·미니맵이 함께 씀), play_mode 가 채워 줌
    score = None            # 점수 (play_mode 가 채워 줌)
    points = 100            # 쓰러뜨리면 받는 기본 점수
    CORPSE_TIME = 1.2       # 쓰러진 뒤 사라지기까지
    drop_pool = []          # 이번 스테이지에서 아직 안 떨어진 적 UI 종류 (같은 종류는 한 번만, PRD 2.4)
    on_drop = None          # 적 UI 가 떨어질 때 부를 함수 (종류, x, y), play_mode 가 채워 줌
    show_hp = staticmethod(lambda: False)    # 적 HP 바 UI 가 켜져 있는지, play_mode 가 채워 줌
    show_alarm = staticmethod(lambda: False)  # 적 경보등 UI 가 켜져 있는지, play_mode 가 채워 줌
    hp_frame = hp_fill = alarm = None
    winding_up = False      # 공격을 준비하는 중인지 (갱단원이 정함)
    DEATH_SOUND = 'enemy_death'
    speed_cap = None        # 이보다 빨리 걷지 않음 (px/s). 두목이 부른 부하만 정함
    hit_angle = None        # 방금 맞은 방향 (총알·던진 UI 가 채움, 넉백용)
    white_t = 0.0           # 하얗게 번쩍이는 남은 시간
    flash_cd = 0.0          # 다시 번쩍일 수 있기까지 남은 시간
    knock = None            # 넉백 [dx, dy, 지난 시간, 전체 시간]
    KNOCK_MUL = 1.0         # 넉백 배율 (덩치가 크면 작게)
    KILL_SHAKE = True       # 처치할 때 화면을 짧게 흔들지 (두목은 따로 크게 흔듦)
    STEP_GAP = 0.3          # 걸을 때 발소리 간격 (초)
    step_t = 0.0

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.sprites = enemy_sprites.load(self.who)
        self.hp = self.max_hp
        self.facing = 'down'
        self.state = 'wander'
        self.t = 0.0                  # 지금 동작의 재생 시간
        self.moving = False
        self.path = []                # 길찾기로 잡은 지점 목록
        self.path_goal = None
        self.stuck_t = 0.0            # 길을 따라가는데 못 움직인 시간
        self.slow_t = 0.0             # 0 보다 크면 맞아서 느려진 상태
        self.flash_t = 0.0            # 맞은 순간 잠깐 반투명하게
        self.carried = None           # 주운(또는 훔친) 내 UI — 머리 위에 들고 다님

    # ---------- 이동 ----------
    def speed(self):
        v = PLAYER_SPEED * ENEMY_SPEED_MUL
        return v * HIT_SLOW_MUL if self.slow_t > 0 else v

    def face_toward(self, dx, dy):
        if abs(dx) >= abs(dy):
            self.facing = 'right' if dx > 0 else 'left'
        else:
            self.facing = 'up' if dy > 0 else 'down'

    def step_toward(self, tx, ty, dt, speed=None):
        """(tx, ty) 쪽으로 한 프레임 이동. 도착했으면 True"""
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        v = speed or self.speed()
        if self.speed_cap is not None:          # 쫓거나 도망칠 때 빨라지는 배율이 붙어도 이 속도까지만
            v = min(v, self.speed_cap)
        v *= dt
        if d <= max(v, 2):
            self.moving = not self.blocked(tx, ty)
            if self.moving:
                self.x, self.y = tx, ty
            return True
        self.face_toward(dx, dy)
        self.moving = self.try_move(dx / d * v, dy / d * v)
        return False

    def look_away_from_wall(self):
        """멈춰 설 때 코앞이 벽·건물이면 트인 쪽으로 돌아섬 (벽만 보고 서 있지 않게)"""
        fx, fy = self.FACING_DIR[self.facing]
        if not self.blocked(self.x + fx * 40, self.y + fy * 40):
            return
        for f in random.sample(list(self.FACING_DIR), 4):
            fx, fy = self.FACING_DIR[f]
            if not any(self.blocked(self.x + fx * d, self.y + fy * d) for d in (40, 80, 120)):
                self.facing = f
                return

    # ---------- 시야 ----------
    FACING_DIR = {'right': (1, 0), 'left': (-1, 0), 'up': (0, 1), 'down': (0, -1)}

    def can_see(self, who, reach=NOTICE_DIST):
        """앞쪽 시야(reach 거리·각도) 안에 있고 건물에 가려지지 않으면 보임 (PRD 2.5 시야).
        아주 가까우면(SENSE_DIST) 어느 방향에 있든 알아챔.
        처음 알아채는 거리는 NOTICE_DIST, 이미 쫓는 중이면 VIEW_DIST 까지 보임"""
        if getattr(who, 'hp', 1) <= 0:            # 쓰러진 보안관은 더 쫓지 않음
            return False
        dx, dy = who.x - self.x, who.y - self.y
        d = math.hypot(dx, dy)
        if d > reach:
            return False
        if d > SENSE_DIST:
            fx, fy = self.FACING_DIR[self.facing]
            cos = (dx * fx + dy * fy) / d
            if cos < math.cos(math.radians(VIEW_ANGLE / 2)):
                return False
        return Body.collision is None or Body.collision.line_clear(self.x, self.y + 10, who.x, who.y + 10)

    # ---------- 길 따라가기 ----------
    def go_to(self, tx, ty):
        """(tx, ty) 까지 건물을 돌아가는 길을 새로 잡음"""
        self.path = pathfind.nav.find(self.x, self.y, tx, ty) if pathfind.nav else [(tx, ty)]
        self.path_goal = (tx, ty)
        return self.path is not None

    def follow_path(self, dt, speed=None):
        """잡아 둔 길을 따라 한 프레임 이동. 끝까지 갔으면 True"""
        if not self.path:
            return True
        tx, ty = self.path[0]
        if self.step_toward(tx, ty, dt, speed) or math.hypot(tx - self.x, ty - self.y) < 6:
            self.path.pop(0)
        self.stuck_t = 0.0 if self.moving else self.stuck_t + dt
        if self.stuck_t > 0.4 and self.path_goal:      # 걸려서 못 가면 지금 자리에서 길을 다시 잡음
            self.stuck_t = 0.0
            self.go_to(*self.path_goal)
        return not self.path

    # ---------- 피격 ----------
    @property
    def alive(self):
        return self.hp > 0

    def hit_by_point(self, px, py):
        """화면에 그려진 몸(발에서 머리까지) 안에 점이 들어오면 맞음"""
        return abs(px - self.x) < 20 and self.y - 4 <= py <= self.y + 80

    def take_hit(self, damage):
        if not self.alive:
            return
        self.roll_enemy_ui()
        self.hp -= damage
        if self.hp <= 0:
            self.juice_hit(True)
            self.die()
            return
        self.juice_hit(False)
        sound.play_at('enemy_hurt', self.x, self.y)
        self.slow_t = HIT_SLOW_TIME           # 맞으면 1.5초 동안 절반 속도 (PRD 2.5)
        self.flash_t = 0.12

    def juice_hit(self, killed):
        """맞은 순간 연출: 하얗게 번쩍임, 넉백, 처치면 더 길게·멀리 + 짧은 흔들림 (규칙은 그대로)"""
        a, self.hit_angle = self.hit_angle, None
        big = killed and juice.KILL_FX
        if juice.FLASH and (big or self.flash_cd <= 0):
            self.white_t = juice.KILL_FLASH_TIME if big else juice.FLASH_TIME
            self.flash_cd = juice.FLASH_GAP
        if juice.KNOCKBACK and a is not None:
            d, t = (juice.KILL_KNOCK_PX, juice.KILL_KNOCK_TIME) if big else (juice.KNOCK_PX, juice.KNOCK_TIME)
            d *= self.KNOCK_MUL
            self.knock = [math.cos(a) * d, math.sin(a) * d, 0.0, t]
        if big and self.KILL_SHAKE and juice.motion():
            fx.shake_at(self.x, self.y, juice.KILL_SHAKE_PX, juice.KILL_SHAKE_TIME)

    def update_juice(self, dt):
        self.white_t = max(0.0, self.white_t - dt)
        self.flash_cd = max(0.0, self.flash_cd - dt)
        if self.knock:                                # 처음엔 빠르게 밀리다 멈춤 (벽은 뚫지 않음)
            kx, ky, t0, total = self.knock
            t1 = min(total, t0 + dt)
            f = juice.ease_out(t1 / total) - juice.ease_out(t0 / total)
            self.try_move(kx * f, ky * f)
            self.knock[2] = t1
            if t1 >= total:
                self.knock = None

    def draw_white(self, sheet, frame, sx, sy, scale, flip, alpha=1.0):
        """맞은 순간 몸 전체를 흰 실루엣으로 덧그림"""
        if self.white_t > 0:
            juice.draw_white(sheet, frame, sx, sy, scale, flip, juice.FLASH_ALPHA * alpha)

    def roll_enemy_ui(self):
        """맞을 때마다 5% 확률로 아직 안 나온 적 UI 하나를 옆 바닥에 떨어뜨림"""
        if Enemy.drop_pool and random.random() < ENEMY_UI_DROP_CHANCE:
            kind = Enemy.drop_pool.pop(random.randrange(len(Enemy.drop_pool)))
            if Enemy.on_drop:
                Enemy.on_drop(kind, self.x, self.y)

    def carry(self, item):
        item.owner = 'enemy'
        self.carried = item

    def drop_carried(self):
        """가진 UI 를 발밑에 떨어뜨림 (내 UI 를 가진 적은 쓰러지면 반드시 떨어뜨림, PRD 2.5)"""
        item, self.carried = self.carried, None
        if item is not None:
            item.owner = 'floor'
            item.x, item.y = self.x, self.y - 6
        return item

    def die(self):
        if getattr(self, 'carried', None) is not None:
            fx.slowmo(0.35, 0.4)                     # 훔쳐 가던 UI 를 되찾는 순간은 잠깐 느리게
        self.drop_carried()
        if Enemy.score is not None:
            Enemy.score.kill(self.points, self.x, self.y)
        self.hp = 0
        self.set_state('dead')
        sound.play_at(self.DEATH_SOUND, self.x, self.y)
        self.moving = False
        self.path = []
        if self in Enemy.group:
            Enemy.group.remove(self)

    def set_state(self, s):
        if s != self.state:
            self.state = s
            self.t = 0.0

    def update(self):
        dt = game_framework.frame_time
        self.t += dt
        self.slow_t = max(0.0, self.slow_t - dt)
        self.flash_t = max(0.0, self.flash_t - dt)
        self.update_juice(dt)
        if self.state == 'dead':
            death = self.sprites['death']
            if self.t > death.duration + self.CORPSE_TIME:
                game_world.remove_object(self)
            return
        self.think(dt)
        if self.moving:                            # 걸을 때 모래 밟는 소리 (화면에서 멀면 안 들림)
            self.step_t -= dt
            if self.step_t <= 0:
                self.step_t = self.STEP_GAP
                sound.play_at('enemy_step', self.x, self.y)
        else:
            self.step_t = 0.0

    def think(self, dt):
        """적마다 하는 행동 (하위 클래스에서 정함)"""
        pass

    # ---------- 그리기 ----------
    def sheet(self):
        """지금 그릴 시트와 좌우 반전 여부"""
        if self.state == 'dead':
            return self.sprites['death'], self.facing == 'left'
        if self.facing == 'up':
            return self.sprites['walk_back'], False
        if self.facing == 'down':
            return self.sprites['walk_front'], False
        return self.sprites['walk_side'], self.facing == 'left'

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        sheet, flip = self.sheet()
        fade = 1.0
        if self.state == 'dead':                 # 다 쓰러진 뒤 서서히 사라짐
            over = self.t - sheet.duration
            fade = max(0.0, 1 - over / self.CORPSE_TIME) if over > 0 else 1.0
            if fade < 1:
                sheet.image.opacify(fade)
        else:
            shadow.draw(sx, sy + 2, 46 * camera.Z)
        soft = self.flash_t > 0 and not (juice.FLASH and juice.can_flash())   # 흰 번쩍임을 못 쓰면 예전처럼 반투명
        if soft:
            sheet.image.opacify(0.45)
        frame = self.frame(sheet)
        sheet.draw(frame, sx, sy, CHAR_SCALE * camera.Z, flip)
        if soft or fade < 1:
            sheet.image.opacify(1.0)
        self.draw_white(sheet, frame, sx, sy, CHAR_SCALE * camera.Z, flip, fade)
        top = sy + 84 * camera.Z                  # 머리 바로 위
        if self.carried is not None:              # 들고 있는 UI 를 머리 위에 (누가 가져갔는지 보이게)
            self.carried.draw_at(sx, top, ground=False)
            top += 76 * camera.Z
        else:
            top = sy + 74 * camera.Z              # 모자 꼭대기
        if self.alive and Enemy.show_hp():
            top = self.draw_hp_bar(sx, top)
        if self.alive and self.winding_up and Enemy.show_alarm():
            self.draw_alarm(sx, top)

    def draw_alarm(self, sx, bottom_y):
        """적 경보등 UI: 공격을 준비하는 적 머리 위에서 경보등이 커졌다 작아지며 번쩍임"""
        if Enemy.alarm is None:
            Enemy.alarm = load_image('resources/ui/item_enemy_alarm.png')
        pulse = 1 + 0.15 * math.sin(self.t * 30)
        size = 30 * camera.Z * pulse
        Enemy.alarm.draw(sx, bottom_y + 17 * camera.Z, size, size)

    def draw_hp_bar(self, sx, bottom_y):
        """적 HP 바 UI 가 켜져 있으면 머리 위에 남은 체력 (해골 틀 + 빨간 막대)"""
        if Enemy.hp_frame is None:
            Enemy.hp_frame = load_image('resources/ui/item_enemy_hp_frame.png')
            Enemy.hp_fill = load_image('resources/ui/item_enemy_hp_fill.png')
        f, g = Enemy.hp_frame, Enemy.hp_fill
        W = 46 * camera.Z
        s = W / f.w
        H = f.h * s
        cy = bottom_y + H / 2 - 30 * s           # 그림 아래 빈 여백만큼 내림
        f.draw(sx, cy, W, H)
        ratio = max(0.0, self.hp / self.max_hp)
        if ratio <= 0:
            return cy + H / 2
        # 틀 안의 빈 칸: 왼쪽 위 기준 x 216~604, y 118~188 / 막대 그림의 빨간 부분: x 36~328, y 54~104
        left = sx - W / 2 + 216 * s
        bottom = cy + H / 2 - 188 * s
        g.clip_draw_to_origin(36, g.h - 104, int(292 * ratio), 50,
                              left, bottom, (604 - 216) * s * ratio, (188 - 118) * s)
        return cy + H / 2 - 30 * s                # 막대 위쪽 (그 위에 경보등을 올림)

    def frame(self, sheet):
        if self.state == 'dead':
            return sheet.frame_at(self.t)
        return sheet.frame_at(self.t) if self.moving else 0     # 서 있을 때는 걷기 첫 장면
