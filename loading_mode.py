"""장면 사이 로딩 화면: 지금 화면을 어둡게 덮고 다음 장면 이름과 도움말을 보여 준 뒤,
그 화면이 떠 있는 동안 다음 장면을 불러옴 (맵 불러오기가 1~2초 걸려도 화면이 멈춰 보이지 않게)"""
import random
from pico2d import *
import game_framework
import stages
from show import font
from text_util import center
from config import SCREEN_W, SCREEN_H

TIPS = [
    'UI 를 거치대에 올려 두면 맵 어디서든 켜져 있다. 대신 도둑이 먼저 노린다',
    '켜 둔 UI 가 적을수록 블라인드 배율로 점수가 크게 붙는다',
    '도둑이 들고 가는 UI 는 바닥에 반짝이는 흔적을 남긴다',
    '들고 있는 UI 를 먹으면(F) 체력이 찬다. 가짜 UI 는 먹으면 오히려 아프다',
    '던진 UI(Q) 는 강한 공격이지만 그 스테이지에서는 다시 못 쓴다',
    '가짜 UI 는 겉모습이 똑같다. 보여 주는 정보가 맞는지 의심하라',
    '두목은 기를 모으는 동안이 피할 기회다',
    '대시(Space) 하는 동안은 맞지 않는다',
]

target = None           # 다음 장면 (모듈)
stage_no = None         # 다음이 게임 화면이면 몇 번째 스테이지
bg = dim = sign = None
t = 0.0
frames = 0
tip = ''
MIN_SHOW = 0.55         # 너무 빨리 지나가 깜빡이지 않게 최소한 보여 주는 시간


def go(mode, stage=None):
    """mode 로 넘어가되 로딩 화면을 거쳐서"""
    global target, stage_no
    target, stage_no = mode, stage
    game_framework.change_mode(__import__('loading_mode'))


def init():
    global bg, dim, sign, t, frames, tip
    bg = load_image('resources/ui/title_bg.png')
    dim = load_image('resources/ui/dim.png')
    sign = load_image('resources/ui/wood_sign.png')
    t, frames = 0.0, 0
    tip = random.choice(TIPS)


def finish():
    pass


def pause():
    pass


def resume():
    pass


def handle_events():
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()


def update():
    global t, frames
    t += game_framework.frame_time
    frames += 1
    if frames >= 3 and t >= MIN_SHOW:          # 로딩 화면이 그려진 뒤에 불러옴 (그동안 이 화면이 떠 있음)
        game_framework.change_mode(target)


def draw():
    clear_canvas()
    bg.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
    dim.opacify(0.82)
    dim.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
    dim.opacify(1.0)
    if stage_no is not None:
        name = stages.STAGES[stage_no].NAME
        parts = name.split('  ', 1)
        y = SCREEN_H / 2 + 60
        sign.draw(SCREEN_W / 2, y, 620, 130)
        if len(parts) == 2:
            center(font(22), SCREEN_W / 2, y + 28, parts[0], (255, 225, 160), 22)
            center(font(40), SCREEN_W / 2, y - 14, parts[1], (255, 240, 210), 40)
        else:
            center(font(40), SCREEN_W / 2, y, name, (255, 240, 210), 40)
        center(font(20), SCREEN_W / 2, SCREEN_H / 2 - 60, 'TIP  ' + tip, (220, 205, 185), 20)
    dots = '.' * (1 + int(t * 4) % 3)
    spin = '|/-\\'[int(t * 10) % 4]
    center(font(26), SCREEN_W - 170, 50, f'{spin} 불러오는 중{dots}', (255, 220, 150), 26)
    update_canvas()
