"""떠돌이 약장수 (Faker): 돌아다니며 가짜 UI 를 뿌림. 공격하지 않고, 맞으면 도망감 (PRD 2.5)"""
import math
import random
from ui_item import UIItem
from grunt import Grunt
import sound


class Peddler(Grunt):
    who = 'peddler'
    max_hp = 50
    points = 200
    WANDER_RANGE = 520
    SPRAY_SPEED = 1.6           # 뿌리기 동작 재생 배속 (91장 → 약 2.4초)
    SPRAY_FRAME = 68            # 코트 속에서 반짝이가 터져 나오는 장면 (이때 가짜 UI 가 떨어짐)
    SPRAY_COOL = (9.0, 14.0)    # 뿌리고 나서 다음까지
    MAX_FAKES = 6               # 맵에 동시에 있을 수 있는 가짜 UI 수
    FLEE_TIME = 4.0
    FLEE_MUL = 1.6              # 도망칠 때는 보안관보다도 빠름
    FAKE_KINDS = ('hp', 'minimap', 'crosshair', 'ammo', 'score')
    on_spray = None             # 가짜 UI 를 떨어뜨릴 함수 (종류, x, y), play_mode 가 채워 줌

    def __init__(self, x, y):
        super().__init__(x, y)
        self.spray_cool = random.uniform(3.0, 7.0)
        self.sprayed = False
        self.flee_t = 0.0

    def speed(self):
        v = super().speed()
        return v * self.FLEE_MUL if self.state == 'flee' else v

    # ---------- 뿌리기 ----------
    @classmethod
    def fakes_on_map(cls):
        return sum(1 for i in UIItem.all if i.is_fake)

    def start_spray(self):
        self.facing = random.choice(('left', 'right'))
        self.moving = False
        self.path = []
        self.goal = None
        self.sprayed = False
        self.set_state('spray')

    def spray(self, dt):
        sheet = self.sprites['spray']
        if not self.sprayed and sheet.frame_at(self.t * self.SPRAY_SPEED) >= self.SPRAY_FRAME:
            self.sprayed = True
            side = 1 if self.facing == 'right' else -1
            x, y = self.x + 48 * side, self.y - 6
            if self.blocked(x, y):
                x, y = self.x, self.y - 6
            sound.play_at('spray', self.x, self.y)
            if Peddler.on_spray:
                Peddler.on_spray(random.choice(self.FAKE_KINDS), x, y)
        if sheet.finished(self.t * self.SPRAY_SPEED):
            self.spray_cool = random.uniform(*self.SPRAY_COOL)
            self.set_state('wander')

    # ---------- 도망 ----------
    def take_hit(self, damage):
        """맞으면 하던 일을 그만두고 보안관 반대쪽으로 달아남 (시야 규칙과 상관없이)"""
        super(Grunt, self).take_hit(damage)
        if self.alive and self.target is not None:
            self.flee_t = self.FLEE_TIME
            if self.state != 'flee':
                self.set_state('flee')
                self.pick_flee_goal()

    def pick_flee_goal(self):
        """보안관에게서 가장 멀어지는, 걸어갈 수 있는 곳"""
        tg = self.target
        base = math.atan2(self.y - tg.y, self.x - tg.x)
        best, best_d = None, -1
        for k in range(12):
            a = base + random.uniform(-1.3, 1.3)
            r = random.uniform(260, 420)
            gx, gy = self.x + math.cos(a) * r, self.y + math.sin(a) * r
            if self.blocked(gx, gy):
                continue
            d = math.hypot(gx - tg.x, gy - tg.y)
            if d > best_d:
                best, best_d = (gx, gy), d
        if best is None or not self.go_to(*best):
            self.path = []

    def flee(self, dt):
        self.flee_t -= dt
        if self.flee_t <= 0:
            self.set_state('wander')
            return
        if self.follow_path(dt) or not self.path:
            self.pick_flee_goal()

    def think(self, dt):
        if self.state == 'flee':
            self.flee(dt)
            return
        if self.state == 'spray':
            self.spray(dt)
            return
        self.spray_cool = max(0.0, self.spray_cool - dt)
        if self.spray_cool <= 0 and self.fakes_on_map() < self.MAX_FAKES:
            self.start_spray()
            return
        if self.state != 'wander':
            self.set_state('wander')
        self.wander(dt)

    winding_up = False          # 공격하지 않음

    def sheet(self):
        if self.state == 'spray':
            return self.sprites['spray'], self.facing == 'left'
        return super(Grunt, self).sheet()

    def frame(self, sheet):
        if self.state == 'spray':
            return sheet.frame_at(self.t * self.SPRAY_SPEED)
        if self.state == 'flee' and self.moving:
            return sheet.frame_at(self.t * self.FLEE_MUL)          # 다리도 빠르게
        return super(Grunt, self).frame(sheet)
