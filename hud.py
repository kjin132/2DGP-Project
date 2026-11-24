"""켜져 있는(손에 들었거나 거치대에 올린) UI 만 화면에 그리는 HUD"""
from pico2d import load_image, load_font
import math
import random
import game_framework
import camera
from config import SCREEN_W, SCREEN_H, MAX_HP, DANGER_HP
from ui_item import UIItem
from score import BLIND_MULT, BLIND_KINDS
from boss import PATTERN_NAME


def _img(name):
    return load_image(f'resources/ui/{name}.png')


class HUD:
    def __init__(self, player, items, pedestals, map_image, map_w, map_h):
        self.player, self.items, self.pedestals = player, items, pedestals
        self.map_image = load_image(map_image)       # 맵 그림을 줄인 것
        self.map_w, self.map_h = map_w, map_h
        self.mouse = (0, 0)
        self.t = 0.0
        self.font = load_font('resources/font/Galmuri11.ttf', 22)
        self.big_font = load_font('resources/font/Galmuri11.ttf', 33)
        self.alert_font = load_font('resources/font/Galmuri11.ttf', 30)
        self.hp_frame, self.hp_fill = _img('item_hp_frame'), _img('item_hp_fill')
        self.minimap = _img('item_minimap')
        self.crosshair = _img('item_crosshair')
        self.aim_dot = _img('aim_dot')
        self.aim_dot.opacify(0.7)
        self.ammo_frame = _img('item_ammo_frame')
        self.bullet = load_image('resources/effect/bullet.png')
        self.score_frame = _img('item_score_frame')
        self.dots = {k: _img('mm_' + k) for k in ('player', 'item', 'pedestal', 'enemy', 'thief', 'exit')}
        self.enemies = []            # 살아 있는 적 (play_mode 가 채워 줌)
        self.exit_gate = None        # 이번 판의 출구 (play_mode 가 채워 줌)
        self.fake_exits = []         # 열리지 않은 출구 후보 (가짜 미니맵이 출구로 보여 줌)
        self.score = None            # 점수 (play_mode 가 채워 줌)
        self.slot = _img('slot')
        self.alerts = []                    # 화면 가운데 위에 잠깐 뜨는 알림 [글자, 색, 남은 시간]
        self.arrow = _img('arrow')
        self.danger = _img('danger_edge')
        self.bars = {k: _img('bar_' + k) for k in ('bg', 'ok', 'mid', 'low')}
        self.revive = {}                    # 되찾아서 다시 켜지는 UI: 종류 → 남은 깜빡임 시간
        self.pointers = []                  # 화면 밖 대상을 가리키는 화살표 [대상, 남은 시간]
        self.boss = None                    # 보스 스테이지의 두목 (play_mode 가 채워 줌)
        self.phase_frame = None
        self.phase_nums = None
        self.small_font = load_font('resources/font/Galmuri11.ttf', 18)

    # ---------- 어떤 UI 를 보여 줄지 ----------
    def shown_item(self, kind):
        """켜져 있는 그 종류의 UI 하나 (진짜를 먼저, 없으면 가짜). 가짜도 화면에는 똑같이 나옴 (PRD 2.5)"""
        best = None
        for i in self.items:
            if i.kind == kind and i.active:
                if best is None or (best.is_fake and not i.is_fake) or \
                        (best.is_fake == i.is_fake and i.durability > best.durability):
                    best = i
        return best

    def noise(self, item, key, amp, period=0.4):
        """손상된 UI 의 흔들리는 값: period 초마다 -amp ~ amp 사이에서 바뀜"""
        r = random.Random(hash((id(item), key, int(self.t / period))))
        return r.uniform(-amp, amp)

    @staticmethod
    def bias(item, key, lo, hi):
        """가짜 UI 가 늘 틀리게 보여 주는 값: 아이템마다 정해진 lo~hi 크기의 어긋남 (부호는 무작위)"""
        r = random.Random(hash((id(item), key)))
        return r.uniform(lo, hi) * r.choice((-1, 1))

    def distort(self, item, key, amp_fake, amp_damaged):
        """가짜면 늘 같은 만큼, 손상됐으면 흔들리며 어긋남"""
        d = 0.0
        if item.is_fake:
            d += self.bias(item, key, amp_fake * 0.5, amp_fake)
        if item.damaged:
            d += self.noise(item, key, amp_damaged)
        return d

    def active_kinds(self):
        return {i.kind for i in self.items if i.active and not i.is_fake}

    def alert(self, text, color=(255, 90, 70), time=2.5):
        self.alerts.append([text, color, time])

    def update(self):
        self.t += game_framework.frame_time
        for a in self.alerts:
            a[2] -= game_framework.frame_time
        self.alerts = [a for a in self.alerts if a[2] > 0]
        for k in list(self.revive):
            self.revive[k] -= game_framework.frame_time
            if self.revive[k] <= 0:
                del self.revive[k]
        for p in self.pointers:
            p[1] -= game_framework.frame_time
        self.pointers = [p for p in self.pointers if p[1] > 0 and p[0].alive]

    def turn_on(self, kind, time=1.0):
        """되찾은 UI 가 HUD 에 다시 켜지는 연출 (잠깐 깜빡이며 켜짐)"""
        self.revive[kind] = time

    def point_at(self, target, time=4.0):
        self.pointers.append([target, time])

    def draw_pointers(self):
        """화면 밖에 있는 대상 쪽 화면 가장자리에 깜빡이는 화살표"""
        for target, left in self.pointers:
            if int(left * 4) % 2:
                continue
            sx, sy = camera.to_screen(target.x, target.y + 40)
            if 0 <= sx <= SCREEN_W and 0 <= sy <= SCREEN_H:
                continue                                    # 화면 안에 보이면 화살표 없음
            cx, cy = SCREEN_W / 2, SCREEN_H / 2
            a = math.atan2(sy - cy, sx - cx)
            m = 50
            k = min((SCREEN_W / 2 - m) / max(abs(math.cos(a)), 1e-6), (SCREEN_H / 2 - m) / max(abs(math.sin(a)), 1e-6))
            self.arrow.composite_draw(a, '', cx + math.cos(a) * k, cy + math.sin(a) * k, 56, 56)
    def draw_alerts(self):
        y = SCREEN_H - 190
        for text, color, left in self.alerts[-3:]:
            if left < 0.6 and int(left * 10) % 2:          # 사라지기 전 깜빡임
                continue
            w = sum(30 if ord(ch) > 0x2E80 else 15 for ch in text)
            x = SCREEN_W / 2 - w / 2
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):     # 어두운 테두리 (배경·캐릭터 위에서도 읽히게)
                self.alert_font.draw(x + ox, y + oy, text, (40, 20, 10))
            self.alert_font.draw(x, y, text, color)
            y -= 40

    # ---------- 각 UI ----------
    def draw_hp(self, item):
        W = 320                                   # 화면에 그릴 틀 가로 길이
        s = W / self.hp_frame.w
        h = self.hp_frame.h * s
        cx, cy = 16 + W / 2, SCREEN_H - 16 - h / 2
        # 틀 그림 안의 빈 칸: 왼쪽 위 기준 x 234~578, y 70~111
        left = cx - W / 2 + 234 * s
        bottom = cy + h / 2 - 111 * s
        slot_w, slot_h = (578 - 234) * s, (111 - 70) * s
        self.hp_frame.draw(cx, cy, W, h)          # 틀 먼저, 게이지는 빈 칸 위에
        hp = self.player.hp + self.distort(item, 'hp', 40, 25)        # 가짜·손상된 HP 바는 틀린 수치
        ratio = min(1.0, max(0.0, hp / MAX_HP))
        if ratio > 0:
            # 게이지 그림의 막대 부분: 왼쪽 위 기준 x 19~288, y 22~70
            src_w = int(269 * ratio)
            self.hp_fill.clip_draw_to_origin(19, self.hp_fill.h - 70, src_w, 48,
                                             left, bottom, slot_w * ratio, slot_h)

    def draw_minimap(self, item):
        S = 220
        cx, cy = SCREEN_W - 16 - S / 2, SCREEN_H - 16 - S / 2
        k = S / self.minimap.w
        self.minimap.draw(cx, cy, S, self.minimap.h * k)
        # 양피지 안쪽: 왼쪽 위 기준 x 160~815, y 159~818
        left = cx - S / 2 + 160 * k
        top = cy + self.minimap.h * k / 2 - 159 * k
        iw, ih = (815 - 160) * k, (818 - 159) * k
        # 맵이 가로로 길어서 양피지 안에 비율을 지켜 넣고 위아래는 가운데 정렬
        mw = iw
        mh = iw * self.map_h / self.map_w
        top -= (ih - mh) / 2
        iw, ih = mw, mh
        self.map_image.draw(left + iw / 2, top - ih / 2, iw, ih)
        mx = lambda x: left + x / self.map_w * iw
        my = lambda y: top - ih + y / self.map_h * ih
        for p in self.pedestals:
            self.dots['pedestal'].draw(mx(p.x), my(p.y), 8, 8)
        for i in self.items:
            if i.owner == 'floor':
                self.dots['item'].draw(mx(i.x), my(i.y), 8, 8)
        def off(o, key):          # 가짜는 적 위치가 어긋나고, 손상되면 흔들림 (PRD 2.5 가짜 미니맵)
            return (self.distort(item, (key, id(o), 'x'), 260, 140), self.distort(item, (key, id(o), 'y'), 200, 110))
        for e in self.enemies:                  # 적 위치 (PRD 2.3 미니맵: 적 위치)
            if e.who != 'thief':
                ox, oy = off(e, 'e')
                self.dots['enemy'].draw(mx(e.x + ox), my(e.y + oy), 7, 7)
        for e in self.enemies:                  # 도둑은 크게 깜빡이며 (미니맵이 있으면 추적 가능, PRD 2.10)
            if e.who == 'thief':
                s = 12 if int(self.t * 5) % 2 else 9
                ox, oy = off(e, 't')
                self.dots['thief'].draw(mx(e.x + ox), my(e.y + oy), s, s)
        if self.exit_gate is not None:          # 출구 (화면 밖의 출구는 미니맵에만 보임, PRD 2.8.1)
            g = self.exit_gate
            s = 13 + 2 * math.sin(self.t * 4)
            gx, gy = g.x, g.y
            if item.is_fake and self.fake_exits:             # 가짜 미니맵은 출구가 아닌 곳을 출구로 보여 줌
                gx, gy = self.fake_exits[int(abs(self.bias(item, 'exit', 1, 99))) % len(self.fake_exits)]
            self.dots['exit'].draw(mx(gx), my(gy), s, s)
        self.dots['player'].draw(mx(self.player.x), my(self.player.y), 10, 10)

    def draw_ammo(self, item):
        W = 280
        s = W / self.ammo_frame.w
        h = self.ammo_frame.h * s
        cx, cy = 16 + W / 2, 16 + h / 2
        self.ammo_frame.draw(cx, cy, W, h)
        # 탄 칸 9개: 왼쪽 위 기준 x 88 + 72*i (너비 64), y 100~211
        shown = int(round(self.player.ammo + self.distort(item, 'ammo', 4, 2.5)))   # 가짜·손상은 틀린 탄 수
        for i in range(min(9, max(0, shown))):
            x = cx - W / 2 + (88 + 72 * i + 32) * s
            y = cy + h / 2 - 155.5 * s
            self.bullet.draw(x, y, 64 * s * 0.75, 111 * s * 0.9)
        if self.player.reload_t > 0:
            self.font.draw(cx - W / 2, cy + h / 2 + 14, '재장전...', (255, 230, 170))

    def draw_score(self, item):
        W = 150
        s = W / self.score_frame.w
        h = self.score_frame.h * s
        cx, cy = SCREEN_W / 2, SCREEN_H - 12 - h / 2
        self.score_frame.draw(cx, cy, W, h)
        value = self.score.fake_value if item.is_fake else self.score.value   # 가짜 점수판은 오르는 척만 함
        text = f'{value:,}'
        # 숫자는 SCORE 글자 아래 (그림 위쪽 기준 y 약 640)
        self.big_font.draw(cx - len(text) * 9.3, cy + h / 2 - 640 * s, text, (60, 30, 20))
        sc = self.score
        blind = sc.blind_mult()
        if item.is_fake:          # 가짜 점수판은 켜 둔 UI 를 다 세어 그럴듯한 배율을 보여 줌
            blind = BLIND_MULT[len({i.kind for i in self.items if i.active and i.kind in BLIND_KINDS})]
        info = f'블라인드 x{blind:.1f}'
        if sc.combo >= 2:
            info = f'{sc.combo} 콤보 x{sc.combo_mult():.1f}   ' + info
        self.font.draw(cx - len(info) * 6.5, cy - h / 2 - 14, info, (255, 230, 160))

    def draw_crosshair(self, item):
        """가짜 조준선은 실제 탄이 나가는 방향과 조금 어긋나고, 손상되면 흔들림 (PRD 2.5)"""
        mx, my = self.mouse
        if item.is_fake or item.damaged:
            px, py = camera.to_screen(self.player.x, self.player.y + 56)
            a = math.radians(self.distort(item, 'aim', 9, 5))
            dx, dy = mx - px, my - py
            mx, my = px + dx * math.cos(a) - dy * math.sin(a), py + dx * math.sin(a) + dy * math.cos(a)
        self.crosshair.draw(mx, my, 48, 48)

    def draw_aim_dot(self):
        """조준선 UI 가 없을 때는 마우스 위치에 작은 점만 (방향만 알 수 있게)"""
        self.aim_dot.draw(*self.mouse, 10, 10)

    def draw_slots(self):
        """손 슬롯 2칸, 선택한 칸 강조 (PRD 2.1)"""
        size, gap = 64, 10
        x0 = SCREEN_W / 2 - size - gap / 2
        y = 16 + size / 2
        for i in range(2):
            cx = x0 + size / 2 + i * (size + gap)
            sel = (i == self.player.selected)
            self.slot.opacify(1.0 if sel else 0.6)
            self.slot.draw(cx, y, size + (6 if sel else 0), size + (6 if sel else 0))
            item = self.player.hands[i]
            if item:
                k = (size - 14) / max(item.image.w, item.image.h)
                item.image.draw(cx, y, item.image.w * k, item.image.h * k)
                if UIItem.has_durability and item.durability < 100:      # 내구도 막대 (칸 아래)
                    self.draw_bar(cx, y - size / 2 - 6, size - 8, item.durability / 100)
            self.font.draw(cx - size / 2 + 4, y + size / 2 - 10, str(i + 1), (255, 235, 180) if sel else (170, 160, 140))
        self.slot.opacify(1.0)
        if self.player.hands[self.player.selected]:      # 고른 칸에 UI 가 있으면 쓸 수 있는 키 안내
            self.font.draw(x0 + 2 * size + gap + 12, y, 'F 먹기  Q 던지기', (255, 235, 180))

    def draw_bar(self, cx, cy, w, ratio):
        self.bars['bg'].draw(cx, cy, w + 4, 8)
        bar = self.bars['ok' if ratio > 0.5 else 'mid' if ratio > 0.25 else 'low']
        bar.draw_to_origin(cx - w / 2, cy - 2, w * ratio, 4)

    def draw_prompt(self):
        """E 키 안내: 가까운 대상 위에 "E: 줍기" 같은 문구"""
        action, target = self.player.interaction_target()
        if not action:
            return
        label = {'pickup': '줍기', 'take': '줍기', 'install': '설치', 'drop': '내려놓기'}[action]
        tx, ty = (target.x, target.y) if target is not None else (self.player.x, self.player.y)
        sx, sy = camera.to_screen(tx, ty)
        text = f'E: {label}'
        if action == 'pickup':
            text += f' ({target.name})'
        self.font.draw(sx - len(text) * 6, sy + 110 * camera.Z, text, (255, 240, 200))

    # ---------- 보스 ----------
    def outlined(self, font, x, y, text, color):
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            font.draw(x + ox, y + oy, text, (40, 20, 10))
        font.draw(x, y, text, color)

    def draw_boss_bar(self):
        """두목 이름은 늘, 체력 막대는 적 HP 바 UI 가 있을 때만 (정보 없이 싸우는 공포, PRD 3.3)"""
        b = self.boss
        if not b.alive:
            return
        name = '갱단 두목 "UI 수집가"'
        y = 108                                          # 손 슬롯 바로 위 (두목이 다니는 화면 위쪽을 가리지 않게)
        self.outlined(self.font, SCREEN_W / 2 - 115, y + 20, name, (255, 200, 170))
        if 'enemy_hp' in self.active_kinds():
            w = 420
            ratio = max(0.0, b.hp / b.max_hp)
            self.bars['bg'].draw(SCREEN_W / 2, y, w + 6, 16)
            bar = self.bars['ok' if ratio > 2 / 3 else 'mid' if ratio > 1 / 3 else 'low']
            bar.draw_to_origin(SCREEN_W / 2 - w / 2, y - 5, w * ratio, 10)
            for k in (1 / 3, 2 / 3):                     # 페이즈가 바뀌는 자리 눈금
                self.bars['bg'].draw(SCREEN_W / 2 - w / 2 + w * k, y, 3, 16)

    def draw_phase(self, item):
        """보스 페이즈 표시기: 지금 페이즈 숫자와 다음 패턴, 그때까지 남은 시간 (PRD 2.4)"""
        if self.phase_frame is None:
            self.phase_frame = _img('item_boss_phase')
            self.phase_nums = [_img(f'num_{i}') for i in (1, 2, 3)]
        b = self.boss
        if b is None or not b.alive:
            return
        f = self.phase_frame
        W = 300
        s = W / f.w
        H = f.h * s
        cx = SCREEN_W - 16 - W / 2
        cy = SCREEN_H - 16 - 226 - H / 2
        if self.shown_item('minimap') is None:
            cy += 230
        f.draw(cx, cy, W, H)
        # 틀 안의 검은 칸: 왼쪽 위 기준 x 262~730, y 292~528 (숫자는 왼쪽, 글자는 그 오른쪽)
        left = cx - W / 2 + 262 * s
        top, bottom = cy + H / 2 - 292 * s, cy + H / 2 - 528 * s
        num = self.phase_nums[b.phase - 1]
        nh = (top - bottom) * 0.8
        nw = num.w * nh / num.h
        num.draw(left + 6 + nw / 2, (top + bottom) / 2, nw, nh)
        name, left_t = b.next_action
        tx = left + nw + 14
        mid = (top + bottom) / 2
        self.small_font.draw(tx, mid + 21, '다음 패턴', (200, 160, 140))
        color = (255, 120, 90) if left_t <= 0.8 else (255, 230, 200)
        self.small_font.draw(tx, mid, PATTERN_NAME[name], color)
        if left_t > 0:
            self.small_font.draw(tx, mid - 21, f'{left_t:.1f}초 뒤', (220, 200, 180))
        else:
            self.small_font.draw(tx, mid - 21, '지금!', (255, 90, 70))

    def draw_danger(self):
        """HP 바가 없을 때 위험 상태면 화면 가장자리만 붉게 두근거림 (PRD 2.3)"""
        hp = self.player.hp
        if hp <= 0 or hp > DANGER_HP:
            return
        beat = 0.5 + 0.5 * abs(math.sin(self.t * (3 + 3 * (1 - hp / DANGER_HP))))   # 낮을수록 빨리 뜀
        self.danger.opacify(0.45 + 0.55 * beat)
        self.danger.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
        self.danger.opacify(1.0)

    def draw(self):
        if self.shown_item('hp') is None:          # HP 바가 하나도 없을 때만 (가짜 HP 바가 켜져 있어도 안 붉어짐)
            self.draw_danger()
        self.draw_pointers()
        if self.boss is not None:
            self.draw_boss_bar()
        self.draw_alerts()
        self.draw_slots()
        self.draw_prompt()
        aimed = False
        for kind, fn in (('hp', self.draw_hp), ('minimap', self.draw_minimap), ('ammo', self.draw_ammo),
                         ('score', self.draw_score), ('crosshair', self.draw_crosshair),
                         ('boss_phase', self.draw_phase)):
            item = self.shown_item(kind)
            if item is None or (kind in self.revive and int(self.revive[kind] * 8) % 2):
                continue
            if kind == 'crosshair':
                aimed = True
            if item.damaged and int(self.noise(item, 'blink', 1, 0.12) * 10) % 4 == 0:
                continue                                   # 손상된 UI 는 가끔 꺼졌다 켜짐 (깜빡임)
            fn(item)
        if not aimed:
            self.draw_aim_dot()
