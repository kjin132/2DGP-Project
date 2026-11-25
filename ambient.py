"""맵 분위기: 바람에 날리는 먼지, 굴러가는 회전초, 횃불 불티"""
import math
import random
import game_framework
import game_world
import camera
from pico2d import load_image
from body import Body


class Ambient:
    """화면 둘레에서만 도는 먼지·불티 (맨 앞에 그림). 회전초는 따로 맵에 굴려 보냄"""
    DUST = 28

    def __init__(self, stage):
        self.dust_img = load_image('resources/effect/dust.png')
        self.spark = load_image('resources/effect/spark.png')
        self.wind = random.choice((-1, 1)) * random.uniform(40, 70)     # 이 판의 바람 (가로 속도)
        self.tumble = getattr(stage, 'TUMBLEWEEDS', False)
        self.ember_spots = getattr(stage, 'EMBER_SPOTS', [])
        self.tumble_t = random.uniform(3, 6)
        self.dust = []
        self.embers = []
        for _ in range(self.DUST):
            self.dust.append(self.new_mote(anywhere=True))

    @property
    def sort_y(self):
        return -1e9

    def new_mote(self, anywhere=False):
        x = camera.x + random.uniform(0, camera.VIEW_W)
        if not anywhere:                                          # 바람이 불어오는 쪽 가장자리에서
            x = camera.x - 10 if self.wind > 0 else camera.x + camera.VIEW_W + 10
        return [x, camera.y + random.uniform(0, camera.VIEW_H), random.uniform(0.6, 1.4),
                random.uniform(0, math.tau), random.uniform(0.25, 0.6)]

    def update(self):
        dt = game_framework.frame_time
        for m in self.dust:
            m[0] += self.wind * m[2] * dt
            m[1] += math.sin(m[3]) * 8 * dt
            m[3] += dt * 1.7
        L, R = camera.x - 30, camera.x + camera.VIEW_W + 30
        B, T = camera.y - 30, camera.y + camera.VIEW_H + 30
        far = lambda m: m[0] < L - 200 or m[0] > R + 200 or m[1] < B - 200 or m[1] > T + 200   # 카메라가 크게 움직였으면 화면 아무 데나
        self.dust = [m if L <= m[0] <= R and B <= m[1] <= T else self.new_mote(far(m)) for m in self.dust]
        # 횃불 불티: 불꽃에서 하나씩 떠올라 흔들리며 사라짐
        for x, y in self.ember_spots:
            if random.random() < dt * 5:
                self.embers.append([x + random.uniform(-6, 6), y, random.uniform(-10, 10), random.uniform(35, 70), 1.2])
        for e in self.embers:
            e[0] += (e[2] + math.sin(e[4] * 9) * 12) * dt
            e[1] += e[3] * dt
            e[4] -= dt
        self.embers = [e for e in self.embers if e[4] > 0]
        # 회전초
        if self.tumble:
            self.tumble_t -= dt
            if self.tumble_t <= 0:
                self.tumble_t = random.uniform(5, 10)
                self.spawn_tumbleweed()

    def spawn_tumbleweed(self):
        """바람 불어오는 쪽 화면 밖에서 걸을 수 있는 곳을 골라 굴려 보냄"""
        x = camera.x - 40 if self.wind > 0 else camera.x + camera.VIEW_W + 40
        for _ in range(8):
            y = camera.y + random.uniform(30, camera.VIEW_H - 60)
            if Body.collision is None or not Body.collision.blocks_walk(x - 8, y, x + 8, y + 8):
                game_world.add_object(Tumbleweed(x, y, self.wind), 1)
                return

    def draw(self):
        Z = camera.Z
        for x, y, k, ph, a in self.dust:
            sx, sy = camera.to_screen(x, y)
            self.dust_img.opacify(a * (0.6 + 0.4 * math.sin(ph * 2)))
            s = 3 * k * Z
            self.dust_img.draw(sx, sy, s, s)
        self.dust_img.opacify(1.0)
        for x, y, _, _, life in self.embers:
            sx, sy = camera.to_screen(x, y)
            self.spark.opacify(min(1.0, life))
            s = (3 + 3 * life) * Z
            self.spark.draw(sx, sy, s, s)
        self.spark.opacify(1.0)


class Tumbleweed:
    """굴러가는 회전초: 바람을 따라 통통 튀며 지나가고, 막힌 곳에 닿거나 화면에서 멀어지면 사라짐"""
    image = None

    def __init__(self, x, y, wind):
        if Tumbleweed.image is None:
            Tumbleweed.image = load_image('resources/effect/tumbleweed.png')
        self.x, self.y = x, y
        self.vx = wind * random.uniform(2.2, 3.0)
        self.size = random.uniform(26, 38)
        self.t = random.uniform(0, 3)
        self.fade = 1.0
        self.dying = False

    @property
    def sort_y(self):
        return self.y

    def update(self):
        dt = game_framework.frame_time
        self.t += dt
        nx = self.x + self.vx * dt
        ny = self.y + math.sin(self.t * 1.3) * 10 * dt
        if Body.collision is not None and Body.collision.blocks_walk(nx - 8, ny, nx + 8, ny + 8):
            self.dying = True
        else:
            self.x, self.y = nx, ny
        if self.dying:
            self.fade -= dt * 2
        far = abs(self.x - (camera.x + camera.VIEW_W / 2)) > camera.VIEW_W
        if self.fade <= 0 or far:
            game_world.remove_object(self)

    def draw(self):
        Z = camera.Z
        hop = abs(math.sin(self.t * 4)) * 14
        sx, sy = camera.to_screen(self.x, self.y)
        ang = -self.t * self.vx / self.size * 2
        self.image.opacify(max(0.0, self.fade))
        s = self.size * Z
        self.image.composite_draw(ang, '', sx, sy + (hop + self.size / 2) * Z, s, s)
        self.image.opacify(1.0)
