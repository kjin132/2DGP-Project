"""점수 (PRD 2.9): 점수판 UI 가 켜져 있을 때만 쌓이고,
최종 점수 = 기본 점수 × 콤보 배율 × 블라인드 배율. 도둑을 놓친 감점은 점수판이 없어도 깎임."""
import random
import game_framework
import game_world
from effects import FloatText

COMBO_WINDOW = 3.0          # 이 시간 안에 다음 적을 쓰러뜨리면 콤보가 이어짐
CHASE_COMBO_WINDOW = 5.0    # 도둑을 쫓는 중에는 콤보 유지 시간이 늘어남 (PRD 2.10 추격 보상)
COMBO_STEPS = ((10, 2.5), (6, 2.0), (3, 1.5), (1, 1.0))
BLIND_MULT = {4: 1.0, 3: 1.2, 2: 1.4, 1: 1.6, 0: 2.0}
BLIND_KINDS = ('hp', 'minimap', 'crosshair', 'ammo')     # 점수판을 뺀 플레이어 UI 4종


class Score:
    def __init__(self, items):
        self.items = items          # 지금 스테이지의 UI 전부
        self.value = 0
        self.fake_value = 0         # 가짜 점수판에만 보이는 점수 (쌓이는 척만 함)
        self.fake_tick = 0.0
        self.combo = 0
        self.combo_t = 0.0
        self.max_combo = 0
        self.clock = 0.0            # 스테이지 시작부터 흐른 시간
        self.kills = 0              # 쓰러뜨린 적 수 (결과 화면용)
        self.recovered = 0          # 도둑에게서 되찾은 UI 수 (결과 화면용)
        self.blind_time = 0.0       # 블라인드 플레이 시간: 켜진 UI 가 4개보다 적었던 시간 (결과 화면용)
        self.chasing = lambda: False   # 도둑이 UI 를 들고 달아나는 중인지, play_mode 가 채워 줌

    def save(self):
        """다음 스테이지로 넘길 기록"""
        return dict(value=self.value, kills=self.kills, max_combo=self.max_combo, recovered=self.recovered,
                    blind_time=self.blind_time)

    def load(self, d):
        self.value, self.kills = d['value'], d['kills']
        self.max_combo, self.recovered = d['max_combo'], d['recovered']
        self.blind_time = d.get('blind_time', 0.0)

    # ---------- 켜진 UI ----------
    def board_active(self):
        """진짜 점수판이 켜져 있어야 점수가 쌓임 (가짜 점수판은 쌓이는 척만 함)"""
        return any(i.kind == 'score' and i.active and not i.is_fake for i in self.items)

    def blind_count(self):
        kinds = {i.kind for i in self.items if i.active and not i.is_fake and i.kind in BLIND_KINDS}
        return len(kinds)

    def combo_mult(self):
        for n, m in COMBO_STEPS:
            if self.combo >= n:
                return m
        return 1.0

    def blind_mult(self):
        return BLIND_MULT[self.blind_count()]

    # ---------- 점수 ----------
    def popup(self, x, y, text, color=(255, 230, 120)):
        game_world.add_object(FloatText(x, y, text, color), 1)

    def add(self, base):
        """배율을 곱해 더함. 점수판이 꺼져 있으면 0. 실제로 더한 점수를 돌려줌"""
        if not self.board_active():
            if self.fake_board_active():          # 가짜 점수판: 실제보다 부풀려 오르는 척만 함
                self.fake_value = max(self.fake_value, self.value) + int(round(base * 1.5 * self.combo_mult()))
            return 0
        gained = int(round(base * self.combo_mult() * self.blind_mult()))
        self.value += gained
        return gained

    def reward(self, amount):
        """배율·점수판과 상관없이 그대로 더함 (스테이지 탈출 기본 점수)"""
        self.value += amount
        return amount

    def kill(self, base, x, y):
        """적 처치: 콤보를 잇고 점수를 더함. 얻은 점수를 그 자리에 띄움"""
        self.kills += 1
        self.combo = self.combo + 1 if self.combo_t > 0 else 1
        self.max_combo = max(self.max_combo, self.combo)
        self.combo_t = CHASE_COMBO_WINDOW if self.chasing() else COMBO_WINDOW
        gained = self.add(base)
        if gained:
            self.popup(x, y, f'+{gained}')
        return gained

    def penalty(self, amount):
        """점수판과 관계없이 깎임"""
        self.value = max(0, self.value - amount)

    def fake_board_active(self):
        return any(i.kind == 'score' and i.active and i.is_fake for i in self.items)

    def update(self):
        self.clock += game_framework.frame_time
        if self.blind_mult() > 1.0:                # 블라인드 배율이 붙는 동안 (PRD 2.9 결과 화면)
            self.blind_time += game_framework.frame_time
        if self.fake_board_active():               # 가만히 있어도 조금씩 오름 (PRD 2.5 가짜 점수판)
            self.fake_value = max(self.fake_value, self.value)
            self.fake_tick += game_framework.frame_time
            if self.fake_tick >= 1.0:
                self.fake_tick = 0.0
                self.fake_value += 10 * random.randint(1, 5)
        if self.combo_t > 0:
            self.combo_t -= game_framework.frame_time
            if self.combo_t <= 0:
                self.combo = 0
