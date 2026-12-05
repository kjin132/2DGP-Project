"""화면 위 연출: 장면 전환 페이드, 스테이지 시작 간판과 영화 띠, 보스 결투 컷인, 현상금 포스터
모두 실제 시간(fx.real_dt)으로 흘러서 슬로 모션·컷인 멈춤 중에도 제 속도로 움직임"""
import math
from pico2d import load_image, load_font
import fx
import sound
import sheriff_sprites
import enemy_sprites
from text_util import center
from config import SCREEN_W, SCREEN_H

_fonts = {}


def font(size):
    """크기별 갈무리 폰트 (한 번 읽으면 재사용)"""
    size = int(size)
    if size not in _fonts:
        _fonts[size] = load_font('resources/font/Galmuri11.ttf', size)
    return _fonts[size]


def ease_out_back(u):
    """끝에서 살짝 넘쳤다 돌아오는 움직임 (간판이 '툭' 떨어지는 느낌)"""
    c = 1.7
    u -= 1
    return 1 + (c + 1) * u ** 3 + c * u ** 2


class Show:
    FADE = 0.45            # 장면이 시작될 때 검은 화면에서 밝아지는 시간
    INTRO = 2.6            # 스테이지 간판이 머무는 시간
    CUTIN = 2.4            # 보스 결투 컷인 시간
    WANTED = 2.6           # 현상금 포스터가 보이는 시간

    def __init__(self, stage_name, boss=False):
        self.dim = load_image('resources/ui/dim.png')
        self.sign = load_image('resources/ui/wood_sign.png')
        self.poster = load_image('resources/ui/wanted.png')
        self.red = load_image('resources/ui/bar_low.png')
        self.name = stage_name
        self.boss = boss
        self.t = 0.0
        self.wanted_t = None
        if boss:
            fx.freeze(self.CUTIN)                 # 컷인 동안 게임은 멈춤
            self.sheriff = sheriff_sprites.load()['idle_front']
            self.boss_sheet = enemy_sprites.load('boss')['walk_front']
        self.thief_sheet = enemy_sprites.load('thief')['walk_front']

    def wanted(self):
        """무법자 도둑 출현: 현상금 포스터가 위에서 떨어졌다 올라감"""
        self.wanted_t = 0.0

    def update(self):
        dt = fx.real_dt
        before, self.t = self.t, self.t + dt
        # 장면에 맞춘 소리: 간판이 '툭' 닿는 순간(ease_out_back 이 처음 끝에 닿는 0.37 지점), 컷인 칼날·DUEL!
        if self.boss:
            self.cue(before, 0.0, 'boss_dodge')
            self.cue(before, 0.55, 'duel')
        else:
            self.cue(before, 0.25, 'clear')
            self.cue(before, 0.25 + 0.6 * 0.37, 'sign')
        if self.wanted_t is not None:
            if self.wanted_t == 0.0:
                sound.play('poster')
            self.wanted_t += dt
            if self.wanted_t > self.WANTED:
                self.wanted_t = None

    def cue(self, before, at, name):
        """방금 프레임에 at 초를 지났으면 소리"""
        if before <= at < self.t or (at == 0.0 and before == 0.0):
            sound.play(name)

    # ---------- 그리기 ----------
    def draw_under(self):
        """HUD 보다 먼저 (아래에) 그리는 것: 영화 띠와 스테이지 간판 (HP 바·점수판을 가리지 않게)"""
        if not self.boss:
            self.draw_intro()

    def draw(self):
        """HUD 위에 그리는 것: 현상금 포스터, 보스 컷인, 페이드"""
        if self.wanted_t is not None:
            self.draw_wanted()
        if self.boss:
            self.draw_cutin()
        if self.t < self.FADE:                    # 로딩 뒤 검은 화면에서 밝아짐
            self.dim.opacify(1 - self.t / self.FADE)
            self.dim.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
            self.dim.opacify(1.0)

    def bars(self, k):
        """영화처럼 위아래 검은 띠 (k: 0 숨김 ~ 1 다 나옴)"""
        if k <= 0:
            return
        h = 46 * k
        self.dim.draw(SCREEN_W / 2, SCREEN_H - h / 2, SCREEN_W, h)
        self.dim.draw(SCREEN_W / 2, h / 2, SCREEN_W, h)

    def draw_intro(self):
        t = self.t
        if t > self.INTRO + 0.5:
            return
        k = min(1.0, t / 0.35) if t < self.INTRO else max(0.0, 1 - (t - self.INTRO) / 0.4)
        self.bars(k)
        # 나무 간판: 위에서 떨어져 '툭' 멈췄다가, 끝나면 위로 올라감
        W, H = 620, 130
        rest = 215                                 # 캐릭터 발밑과 손 슬롯 사이 (위쪽 HUD·안내 글자를 가리지 않게)
        if t < 0.25:
            return
        if t < 0.85:
            y = SCREEN_H + H - (SCREEN_H + H - rest) * ease_out_back((t - 0.25) / 0.6)
        elif t < self.INTRO:
            y = rest + 3 * math.sin(t * 3)
        else:
            y = rest + (SCREEN_H + H - rest) * min(1.0, (t - self.INTRO) / 0.4) ** 2
        sway = math.sin(t * 2.2) * 0.02 * (1 if t < self.INTRO else 0)
        self.sign.composite_draw(sway, '', SCREEN_W / 2, y, W, H)
        parts = self.name.split('  ', 1)
        if len(parts) == 2:
            center(font(22), SCREEN_W / 2, y + 28, parts[0], (255, 225, 160), 22)
            center(font(40), SCREEN_W / 2, y - 14, parts[1], (255, 240, 210), 40)
        else:
            center(font(40), SCREEN_W / 2, y, self.name, (255, 240, 210), 40)

    def draw_cutin(self):
        """보스 결투 컷인: 보안관과 두목이 양쪽에서 들어오고 가운데에 DUEL!"""
        t = self.t
        if t > self.CUTIN + 0.4:
            return
        out = max(0.0, (t - self.CUTIN) / 0.4)
        self.dim.opacify(0.75 * (1 - out))
        self.dim.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
        self.dim.opacify(1.0)
        slide = 1 - (1 - min(1.0, t / 0.45)) ** 3                 # 빠르게 들어와 멈춤
        gone = out * out
        # 비스듬한 붉은 띠 두 줄
        for k, a in ((1, 0.18), (-1, -0.18)):
            self.red.opacify(0.85 * (1 - out))
            self.red.composite_draw(a, '', SCREEN_W / 2 + k * (1 - slide) * SCREEN_W, SCREEN_H / 2 + k * 120,
                                    SCREEN_W * 1.4, 26)
        self.red.opacify(1.0)
        lx = -300 + (SCREEN_W * 0.27 + 300) * slide - gone * 600
        rx = SCREEN_W + 300 - (SCREEN_W * 0.27 + 300) * slide + gone * 600
        fy = SCREEN_H / 2 - 210
        self.sheriff.draw(0, lx, fy, 1.3)
        self.boss_sheet.draw(int(t * 10) % 6, rx, fy, 1.6, True)
        center(font(26), lx, fy - 34, '보안관', (240, 225, 200), 26)
        center(font(26), rx, fy - 34, '갱단 두목 "UI 수집가"', (255, 170, 140), 26)
        # DUEL! : 커졌다가 '쾅' 하고 자리 잡음
        if t > 0.55:
            u = min(1.0, (t - 0.55) / 0.18)
            size = 150 - 54 * u
            if 0.55 < t < 0.6 + fx.real_dt:
                fx.shake(9, 0.35)
            center(font(size), SCREEN_W / 2, SCREEN_H / 2 + 30, 'DUEL!', (255, 210, 90), size)

    def draw_wanted(self):
        """현상금 포스터: 위에서 툭 떨어져 흔들리다가 위로 올라감"""
        t = self.wanted_t
        s = 0.62
        W, H = self.poster.w * s, self.poster.h * s
        rest = SCREEN_H / 2 - 20                   # 오른쪽 가운데 (미니맵 아래)
        if t < 0.5:
            y = SCREEN_H + H / 2 - (SCREEN_H + H / 2 - rest) * ease_out_back(t / 0.5)
        elif t < self.WANTED - 0.4:
            y = rest
        else:
            y = rest + (H + 60) * ((t - self.WANTED + 0.4) / 0.4) ** 2
        x = SCREEN_W - 30 - W / 2
        self.poster.draw(x, y, W, H)
        # 가운데 칸 (그림 기준 x 60~300, y 104~330) 에 도둑 모습
        box_cx = x
        box_bottom = y + H / 2 - 330 * s
        self.thief_sheet.draw(0, box_cx, box_bottom + 4, 0.52)
