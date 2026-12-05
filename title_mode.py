"""타이틀 화면: 게임 시작 / 순위표 / 끝내기 (PRD 4 화면 전환: 타이틀 → 플레이 → 결과, 타이틀 → 순위표)"""
import math
from pico2d import *
import game_framework
import play_mode
import rank_mode
import sound
from text_util import center, text_width
from config import SCREEN_W, SCREEN_H

MENU = ['게임 시작', '순위표', '끝내기']
MENU_Y = 54                  # 아래쪽 어두운 땅 띠
MENU_SIZE = 30
GAP = 120

bg = dim = big = font = small = None
sel = 0
t = 0.0
mouse = (0, 0)


def init():
    global bg, dim, big, font, small, t
    bg = load_image('resources/ui/title_bg.png')
    dim = load_image('resources/ui/dim.png')
    big = load_font('resources/font/Galmuri11.ttf', 84)
    font = load_font('resources/font/Galmuri11.ttf', MENU_SIZE)
    small = load_font('resources/font/Galmuri11.ttf', 20)
    t = 0.0
    sound.music('title')
    show_cursor()


def finish():
    pass


def pause():
    pass


def resume():
    show_cursor()


def item_x(i):
    """메뉴 i 번째 글자의 가운데 x (가로로 나란히)"""
    widths = [text_width(m, MENU_SIZE) for m in MENU]
    total = sum(widths) + GAP * (len(MENU) - 1)
    x = SCREEN_W / 2 - total / 2
    for k in range(i):
        x += widths[k] + GAP
    return x + widths[i] / 2


def hit(mx, my):
    """마우스가 올라간 메뉴 번호 (없으면 None)"""
    for i, m in enumerate(MENU):
        w = text_width(m, MENU_SIZE)
        if abs(mx - item_x(i)) < w / 2 + 24 and abs(my - MENU_Y) < 26:
            return i
    return None


def choose(i):
    sound.play('menu_ok')
    if i == 0:
        start_game()
    elif i == 1:
        game_framework.push_mode(rank_mode)
    else:
        game_framework.quit()


def start_game():
    play_mode.go_stage(0)                     # 로딩 화면을 거쳐 스테이지 1


def handle_events():
    global sel, mouse
    before = sel
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN:
            if e.key == SDLK_ESCAPE:
                game_framework.quit()
            elif e.key in (SDLK_LEFT, SDLK_a, SDLK_UP, SDLK_w):
                sel = (sel - 1) % len(MENU)
            elif e.key in (SDLK_RIGHT, SDLK_d, SDLK_DOWN, SDLK_s):
                sel = (sel + 1) % len(MENU)
            elif e.key in (SDLK_RETURN, SDLK_SPACE, SDLK_KP_ENTER):
                choose(sel)
        elif e.type == SDL_MOUSEMOTION:
            mouse = (e.x, SCREEN_H - 1 - e.y)
            i = hit(*mouse)
            if i is not None:
                sel = i
        elif e.type == SDL_MOUSEBUTTONDOWN and e.button == SDL_BUTTON_LEFT:
            i = hit(e.x, SCREEN_H - 1 - e.y)
            if i is not None:
                choose(i)
    if sel != before:
        sound.play('menu_move')


def update():
    global t
    t += game_framework.frame_time


def draw():
    clear_canvas()
    bg.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
    # 제목: 하늘의 어두운 띠 위에
    k = min(1.0, t / 0.8)
    y = SCREEN_H - 150 + (1 - k) * 30
    center(big, SCREEN_W / 2, y, 'LOST INTERFACE', (255, 214, 120), 84)
    center(small, SCREEN_W / 2, y - 62, '잃어버린 UI 를 되찾아라, 보안관', (245, 225, 200), 20)
    # 메뉴: 아래쪽 땅 띠에 가로로
    dim.opacify(0.55)
    dim.draw(SCREEN_W / 2, MENU_Y, SCREEN_W, 70)
    dim.opacify(1.0)
    for i, m in enumerate(MENU):
        x = item_x(i)
        if i == sel:
            bob = 3 * math.sin(t * 6)
            center(font, x, MENU_Y, m, (255, 220, 110), MENU_SIZE)
            w = text_width(m, MENU_SIZE)
            center(font, x - w / 2 - 22 + bob, MENU_Y, '▶', (255, 140, 80), MENU_SIZE)
        else:
            center(font, x, MENU_Y, m, (210, 195, 175), MENU_SIZE)
    small.draw(14, 18, 'Enter·클릭: 고르기   ESC: 끝내기', (190, 175, 160))
    if t < 0.45:                              # 검은 화면에서 밝아짐
        dim.opacify(1 - t / 0.45)
        dim.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
        dim.opacify(1.0)
    update_canvas()
