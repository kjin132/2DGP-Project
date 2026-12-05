"""다이너마이트 광부 (Breaker): 보안관보다 UI 를 먼저 노려 다이너마이트를 던져 내구도를 깎음 (PRD 2.5)"""
import math
import random
import game_world
from ui_item import UIItem
from body import Body
from grunt import Grunt
from dynamite import Dynamite
import sound
from config import MINER_THROW_RANGE, MINER_AWARE_DIST, MINER_THROW_COOL, MINER_RELEASE_FRAME
from config import VIEW_DIST, NOTICE_DIST


class Miner(Grunt):
    who = 'miner'
    max_hp = 40
    points = 150
    THROW_SPEED = 1.5           # 던지기 동작 재생 배속 (57장 → 약 1.6초)
    TOO_CLOSE = 110             # 보안관이 이만큼 가까우면 물러서며 거리를 벌림

    def __init__(self, x, y):
        super().__init__(x, y)
        self.throw_cool = random.uniform(0.5, 1.5)
        self.aim = None             # 던질 곳 (x, y)
        self.released = False
        self.mark = None            # 지금 노리는 것 (UI 또는 보안관)

    # ---------- 노릴 것 고르기 ----------
    @staticmethod
    def spot(o):
        """노리는 대상의 지금 위치"""
        if isinstance(o, UIItem) and o.owner == 'player':
            return Grunt.target.x, Grunt.target.y
        return o.x, o.y

    def clear_to(self, x, y):
        return Body.collision is None or Body.collision.line_clear(self.x, self.y + 10, x, y + 10)

    def choose_mark(self, sees_player):
        """UI 먼저: 거치대 위 → 보안관이 든 것. 그다음이 보안관 자신 (PRD 2.5). 바닥 UI 는 노리지 않음"""
        best, best_rank = None, None
        for it in UIItem.all:
            if it.is_enemy_ui:
                continue
            if it.owner == 'pedestal':           # 바닥에 놓인 UI 는 노리지 않음
                rank = 0
            elif it.owner == 'player' and sees_player:
                rank = 2
            else:
                continue
            x, y = self.spot(it)
            d = math.hypot(x - self.x, y - self.y)
            if d > (VIEW_DIST if rank == 2 else MINER_AWARE_DIST):
                continue
            key = (rank, d)
            if best_rank is None or key < best_rank:
                best, best_rank = it, key
        if best is None and sees_player:
            best = self.target
        return best

    # ---------- 행동 ----------
    def start_throw(self, x, y):
        self.facing = 'right' if x >= self.x else 'left'
        r = random.uniform(0, 22)                       # 조금씩 빗나감
        a = random.uniform(0, math.tau)
        self.aim = (x + math.cos(a) * r, y + math.sin(a) * r)
        self.released = False
        self.moving = False
        self.path = []
        self.set_state('throw')

    def throw(self, dt):
        sheet = self.sprites['throw']
        frame = sheet.frame_at(self.t * self.THROW_SPEED)
        if not self.released and frame >= MINER_RELEASE_FRAME:
            self.released = True
            side = 1 if self.facing == 'right' else -1
            game_world.add_object(Dynamite(self.x + 22 * side, self.y, 82, *self.aim), 1)
            sound.play_at('dyn_throw', self.x, self.y)
        if sheet.finished(self.t * self.THROW_SPEED):
            self.throw_cool = MINER_THROW_COOL
            self.set_state('wander')
            self.goal = None

    def back_off(self, dt):
        """보안관이 너무 가까우면 반대쪽으로 물러섬 (던질 거리 확보)"""
        tg = self.target
        dx, dy = self.x - tg.x, self.y - tg.y
        d = math.hypot(dx, dy) or 1
        self.step_toward(self.x + dx / d * 60, self.y + dy / d * 60, dt)
        self.face_toward(-dx, -dy)
        return self.moving

    def approach(self, dt, x, y):
        """던질 수 있는 곳까지 다가감 (건물은 길찾기로 돌아감)"""
        if self.clear_to(x, y):
            self.path = []
            self.step_toward(x, y, dt)
            if self.moving:
                return
        self.replan -= dt
        if not self.path or self.replan <= 0:
            self.go_to(x, y)
            self.replan = 0.5
        self.follow_path(dt)

    def think(self, dt):
        if self.state == 'throw':
            self.throw(dt)
            return
        self.throw_cool = max(0.0, self.throw_cool - dt)
        tg = self.target
        reach = VIEW_DIST if self.state == 'chase' else NOTICE_DIST
        sees = tg is not None and self.can_see(tg, reach)
        if sees:
            self.last_seen = (tg.x, tg.y)
        mark = self.choose_mark(sees) if tg is not None else None
        self.mark = mark
        if mark is None:
            if self.state == 'chase':
                self.set_state('search' if self.last_seen else 'wander')
            if self.state == 'search':
                self.search(dt)
            else:
                self.wander(dt)
            return
        if self.state != 'chase':
            self.set_state('chase')
        x, y = self.spot(mark)
        d = math.hypot(x - self.x, y - self.y)
        if sees and math.hypot(tg.x - self.x, tg.y - self.y) < self.TOO_CLOSE and self.throw_cool > 0:
            if self.back_off(dt):
                return
        if d < MINER_THROW_RANGE and self.clear_to(x, y):
            self.moving = False
            self.face_toward(x - self.x, y - self.y)
            if self.throw_cool <= 0:
                self.start_throw(x, y)
            return
        self.approach(dt, x, y)

    @property
    def winding_up(self):
        """다이너마이트에 불을 붙여 드는 중 (적 경보등 UI 가 알려 주는 순간)"""
        return self.state == 'throw' and not self.released

    def sheet(self):
        if self.state == 'throw':
            return self.sprites['throw'], self.facing == 'left'
        return super(Grunt, self).sheet()

    def frame(self, sheet):
        if self.state == 'throw':
            return sheet.frame_at(self.t * self.THROW_SPEED)
        return super(Grunt, self).frame(sheet)
