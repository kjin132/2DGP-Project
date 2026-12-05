"""다이너마이트: 광부가 던지면 포물선으로 날아가 떨어진 뒤 잠깐 있다 터짐 (PRD 2.5 Breaker)"""
import math
import game_framework
import fx
import game_world
import camera
import shadow
import sound
from pico2d import load_image
from sprite import SpriteSheet
from config import DYNAMITE_FUSE, DYNAMITE_RADIUS, DYNAMITE_UI_DAMAGE, DYNAMITE_DAMAGE


class Dynamite:
    image = None
    spark = None
    LENGTH = 30          # 화면에서 막대 길이 (월드 px)
    PEAK = 90            # 포물선 꼭대기 높이

    def __init__(self, x, y, z, tx, ty):
        if Dynamite.image is None:
            Dynamite.image = load_image('resources/miner/dynamite.png')
            Dynamite.spark = load_image('resources/effect/spark.png')
        self.sx, self.sy, self.z0 = x, y, z
        self.tx, self.ty = tx, ty
        self.x, self.y, self.z = x, y, z
        d = math.hypot(tx - x, ty - y)
        self.flight = 0.5 + d / 900            # 멀수록 오래 날아감
        self.t = 0.0
        self.spin = 1 if tx >= x else -1
        self.thudded = False                   # 땅에 떨어지는 소리를 냈는지

    @property
    def sort_y(self):
        return self.y

    @property
    def landed(self):
        return self.t >= self.flight

    def update(self):
        self.t += game_framework.frame_time
        u = min(1.0, self.t / self.flight)
        self.x = self.sx + (self.tx - self.sx) * u
        self.y = self.sy + (self.ty - self.sy) * u
        self.z = self.z0 * (1 - u) + 4 * self.PEAK * u * (1 - u)
        if self.landed and not self.thudded:   # 떨어져 '툭' 하고 심지가 '치익' 탐
            self.thudded = True
            sound.play_at('dyn_land', self.x, self.y)
            sound.play_at('fuse', self.x, self.y)
        if self.t >= self.flight + DYNAMITE_FUSE:
            game_world.remove_object(self)
            game_world.add_object(Explosion(self.x, self.y), 1)

    def draw(self):
        Z = camera.Z
        sx, sy = camera.to_screen(self.x, self.y)
        shadow.draw(sx, sy, 22 * Z)
        k = self.LENGTH * Z / self.image.h
        if self.landed:
            ang = math.pi / 2                         # 바닥에 옆으로 누움
            cy = sy + 5 * Z
        else:
            ang = self.spin * -self.t * 14            # 날아가며 빙글빙글
            cy = sy + self.z * Z
        self.image.rotate_draw(ang, sx, cy, self.image.w * k, self.image.h * k)
        # 타들어 가는 심지 불꽃 (막대 위쪽 끝)
        fx = sx + math.sin(-ang) * self.LENGTH * Z * 0.5
        fy = cy + math.cos(ang) * self.LENGTH * Z * 0.5
        s = (10 + 4 * math.sin(self.t * 40)) * Z
        self.spark.draw(fx, fy, s, s)


class Explosion:
    """폭발: 범위 안의 거치대·손에 든 UI 내구도와 보안관 체력을 깎음 (터지는 순간 한 번). 바닥 UI 는 안 깎임"""
    sheet = None
    SCALE = 0.85
    targets_player = None       # 보안관 (play_mode 가 채워 줌)
    items = []                  # 모든 UI (play_mode 가 채워 줌)

    def __init__(self, x, y):
        if Explosion.sheet is None:
            Explosion.sheet = SpriteSheet('resources/boss/explosion.png', 384, 218, 8, 89, (192, 108), fps=40, loop=False)
        self.x, self.y = x, y
        self.t = 0.0
        fx.shake_at(x, y, 9, 0.45)
        sound.play_at('explosion', x, y)
        self.blast()

    def blast(self):
        p = Explosion.targets_player
        if p is not None and math.hypot(p.x - self.x, p.y - self.y) < DYNAMITE_RADIUS * 0.8:
            p.take_hit(DYNAMITE_DAMAGE)
        for item in list(Explosion.items):
            if item.owner == 'player' and p is not None:
                ix, iy = p.x, p.y                     # 들고 있는 UI 는 보안관과 함께 맞음
            elif item.owner == 'pedestal':           # 바닥에 놓인 UI 는 폭발에도 멀쩡함
                ix, iy = item.x, item.y
            else:
                continue
            if math.hypot(ix - self.x, iy - self.y) < DYNAMITE_RADIUS:
                item.damage(DYNAMITE_UI_DAMAGE)

    @property
    def sort_y(self):
        return self.y - 30

    def update(self):
        self.t += game_framework.frame_time
        if self.sheet.finished(self.t):
            game_world.remove_object(self)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        self.sheet.draw(self.sheet.frame_at(self.t), sx, sy, self.SCALE * camera.Z)
