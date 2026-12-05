"""두목 "UI 수집가"의 공격: 쌍권총 총알, 붉은 에너지탄과 그 폭발, 끌어당겨지는 UI (PRD 2.7)"""
import math
import game_framework
import fx
import game_world
import camera
import shadow
import sound
import enemy_sprites
from pico2d import load_image
from config import (BOSS_BULLET_SPEED, BOSS_BULLET_DAMAGE, BOSS_BLAST_SPEED, BOSS_BLAST_DAMAGE,
                    BOSS_BLAST_RADIUS, BOSS_BLAST_UI_DAMAGE, BULLET_SIZE)


class BossBullet:
    """두목의 총알: 보안관만 맞힘. 대시 중(무적)이면 그대로 지나감"""
    image = None
    collision = None    # 맵 충돌 격자, play_mode 가 채워 줌
    obstacles = []      # 거치대
    target = None       # 보안관

    def __init__(self, x, y, angle, height):
        if BossBullet.image is None:
            BossBullet.image = load_image('resources/effect/bullet.png')
        self.x, self.y = x, y              # 그림 위치 (총구 높이)
        self.height = height
        self.angle = angle
        self.vx = math.cos(angle) * BOSS_BULLET_SPEED
        self.vy = math.sin(angle) * BOSS_BULLET_SPEED
        self.life = 1.6

    @property
    def sort_y(self):
        return self.y - self.height

    def update(self):
        dt = game_framework.frame_time
        n = max(1, math.ceil(BOSS_BULLET_SPEED * dt / 8))         # 8px 씩 나눠 판정 (뚫고 지나가지 않게)
        for _ in range(n):
            if self.step(dt / n):
                return

    def step(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        gx, gy = self.x, self.y - self.height                     # 바닥 위치
        if self.life <= 0 or (self.collision and self.collision.blocks_bullet(gx, gy)) or \
                any(o.blocks_point(self.x, self.y) for o in self.obstacles):
            if self.life > 0:
                sound.play_at('bullet_wall', self.x, self.y)
            game_world.remove_object(self)
            return True
        p = self.target
        if p is not None and p.hp > 0 and abs(p.x - gx) < 18 and -6 <= self.y - p.y <= 80:
            if p.take_hit(BOSS_BULLET_DAMAGE):
                game_world.remove_object(self)
                return True
        return False

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        Z = camera.Z
        self.image.composite_draw(self.angle - math.pi / 2, '', sx, sy,
                                  BULLET_SIZE[0] * 1.4 * Z, BULLET_SIZE[1] * 1.4 * Z)


class EnergyBall:
    """붉은 에너지탄: 처음 잠깐은 보안관 쪽으로 살짝 휘어 오고, 벽·거치대·보안관에 닿으면 터짐"""
    collision = None
    obstacles = []
    target = None
    HOMING_TIME = 0.6          # 이 시간 동안만 방향을 조금씩 틀어 따라옴
    TURN = math.radians(40)    # 1초에 틀 수 있는 각도
    RANGE = 1100
    DRAW = 0.55                # 그림 배율 (지름 약 60px)

    def __init__(self, x, y, height, angle):
        self.sheet = enemy_sprites.load('boss')['fireball']
        self.x, self.y = x, y              # 바닥 위치
        self.height = height
        self.angle = angle
        self.t = 0.0
        self.dist = 0.0

    @property
    def sort_y(self):
        return self.y

    def update(self):
        dt = game_framework.frame_time
        self.t += dt
        p = self.target
        if p is not None and self.t < self.HOMING_TIME and p.hp > 0:
            want = math.atan2(p.y - self.y, p.x - self.x)
            diff = (want - self.angle + math.pi) % math.tau - math.pi
            self.angle += max(-self.TURN * dt, min(self.TURN * dt, diff))
        step = BOSS_BLAST_SPEED * dt
        self.x += math.cos(self.angle) * step
        self.y += math.sin(self.angle) * step
        self.dist += step
        hit_wall = self.collision and self.collision.blocks_bullet(self.x, self.y)
        hit_obj = any(o.blocks_point(self.x, self.y + self.height) for o in self.obstacles)
        hit_p = p is not None and p.hp > 0 and not p.invincible and \
            math.hypot(p.x - self.x, (p.y - self.y) * 1.4) < 34
        if hit_wall or hit_obj or hit_p or self.dist > self.RANGE:
            game_world.remove_object(self)
            game_world.add_object(BlastExplosion(self.x, self.y), 1)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        Z = camera.Z
        shadow.draw(sx, sy, 50 * Z)
        self.sheet.draw(self.sheet.frame_at(self.t), sx, sy + self.height * Z, self.DRAW * Z,
                        angle=self.angle or 1e-6)


class BlastExplosion:
    """에너지탄 폭발: 범위 안의 보안관 체력과 손에 든·거치대 위 UI 내구도를 깎음 (터지는 순간 한 번)"""
    target = None
    items = []
    SCALE = 0.75

    def __init__(self, x, y):
        self.sheet = enemy_sprites.load('boss')['explosion']
        self.x, self.y = x, y
        self.t = 0.0
        fx.shake_at(x, y, 13, 0.7, 1000)
        sound.play_at('blast', x, y)
        p = self.target
        if p is not None and math.hypot(p.x - x, (p.y - y) * 1.3) < BOSS_BLAST_RADIUS:
            p.take_hit(BOSS_BLAST_DAMAGE)
        for item in list(self.items):
            if item.owner == 'player' and p is not None:
                ix, iy = p.x, p.y
            elif item.owner == 'pedestal':
                ix, iy = item.x, item.y
            else:
                continue
            if math.hypot(ix - x, iy - y) < BOSS_BLAST_RADIUS:
                item.damage(BOSS_BLAST_UI_DAMAGE)

    @property
    def sort_y(self):
        return self.y - 40

    def update(self):
        self.t += game_framework.frame_time * 1.6
        if self.sheet.finished(self.t):
            game_world.remove_object(self)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        self.sheet.draw(self.sheet.frame_at(self.t), sx, sy - 20 * camera.Z, self.SCALE * camera.Z)


class PulledUI:
    """두목에게 끌려가는 UI: 소용돌이를 그리며 날아가 두목 손에 빨려 들어감"""
    TIME = 0.55

    def __init__(self, item, x0, y0, boss):
        self.item, self.boss = item, boss
        self.x0, self.y0 = x0, y0
        self.x, self.y = x0, y0
        self.t = 0.0

    @property
    def sort_y(self):
        return self.y - 60

    def update(self):
        self.t += game_framework.frame_time
        u = min(1.0, self.t / self.TIME)
        e = u * u * (3 - 2 * u)
        hx, hy = self.boss.hand()
        swirl = math.sin(u * math.pi) * 40
        a = math.atan2(hy - self.y0, hx - self.x0) + math.pi / 2
        self.x = self.x0 + (hx - self.x0) * e + math.cos(a) * swirl
        self.y = self.y0 + (hy - self.y0) * e + math.sin(a) * swirl
        self.item.t += game_framework.frame_time
        if u >= 1:
            game_world.remove_object(self)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        self.item.draw_at(sx, sy, ground=False)
