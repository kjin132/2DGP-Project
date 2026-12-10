import math
from pico2d import load_image
import game_framework
import sound
import game_world
import camera
from config import BULLET_SPEED, BULLET_LIFE, BULLET_SIZE, BULLET_DAMAGE


STEP = 8              # 한 번에 움직여 판정하는 최대 거리 (px)


class Bullet:
    image = None
    collision = None    # 맵 충돌 격자
    obstacles = []      # 거치대처럼 따로 놓인 물체, play_mode 가 채워 줌
    targets = []        # 맞을 수 있는 적 목록
    live = []           # 지금 날아가는 보안관 총알 (두목이 보고 피함)

    def __init__(self, x, y, angle):
        if Bullet.image is None:
            Bullet.image = load_image('resources/effect/bullet.png')   # 탄두가 위를 보는 그림
        self.x, self.y = x, y          # y 는 그림 위치(총구 높이)
        self.height = 56               # 바닥에서 총구까지 높이, 그리는 순서 정렬용
        self.angle = angle
        self.vx = math.cos(angle) * BULLET_SPEED
        self.vy = math.sin(angle) * BULLET_SPEED
        self.life = BULLET_LIFE
        Bullet.live.append(self)

    @property
    def sort_y(self):
        return self.y - self.height

    def remove(self):
        if self in Bullet.live:
            Bullet.live.remove(self)
        game_world.remove_object(self)

    def update(self):
        """한 프레임 이동을 8px 이하 조각으로 나눠 판정 (프레임이 느려도 얇은 벽·적을 뚫고 지나가지 않게)"""
        dt = game_framework.frame_time
        n = max(1, math.ceil(math.hypot(self.vx, self.vy) * dt / STEP))
        for _ in range(n):
            if self.step(dt / n):
                return

    def step(self, dt):
        """조금 움직이고 판정. 사라졌으면 True"""
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        # 맵은 총알의 바닥 위치(그림 위치에서 총구 높이만큼 아래)로 판정
        hit_map = Bullet.collision and Bullet.collision.blocks_bullet(self.x, self.y - self.height)
        if self.life <= 0 or hit_map or any(o.blocks_point(self.x, self.y) for o in Bullet.obstacles):
            if self.life > 0:
                sound.play_at('bullet_wall', self.x, self.y)     # 벽·거치대에 '탁'
            self.remove()
            return True
        for e in Bullet.targets:
            if e.alive and e.hit_by_point(self.x, self.y):
                sound.play_at('bullet_flesh', self.x, self.y)
                e.hit_angle = self.angle               # 넉백 방향 (연출용)
                e.take_hit(BULLET_DAMAGE)
                self.remove()
                return True
        return False

    def draw(self):
        # 그림이 위(+90도)를 보고 있으므로 90도 빼서 날아가는 방향을 보게 함
        sx, sy = camera.to_screen(self.x, self.y)
        Bullet.image.composite_draw(self.angle - math.pi / 2, '', sx, sy,
                                    BULLET_SIZE[0] * camera.Z, BULLET_SIZE[1] * camera.Z)
