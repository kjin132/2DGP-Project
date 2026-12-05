"""일시 정지: 게임 중 ESC. 게임 시간은 멈추고, 계속할지·처음부터 다시 할지·타이틀로 나갈지 고름"""
from pico2d import *
import game_framework
import play_mode
import sound
from show import font
from text_util import center, text_width
from config import SCREEN_W, SCREEN_H

MENU = ['계속하기', '처음부터 다시', '타이틀로 나가기']
SIZE = 32
GAP = 64                 # 메뉴 줄 간격
TOP = SCREEN_H / 2 + 40  # 첫 메뉴 줄 높이

dim = None
sel = 0
t = 0.0


def init():
    global dim, sel, t
    dim = load_image('resources/ui/dim.png')
    sel, t = 0, 0.0
    sound.pause_all(True)
    show_cursor()


def finish():
    pass


def pause():
    pass


def resume():
    pass


def item_y(i):
    return TOP - i * GAP


def hit(mx, my):
    for i, m in enumerate(MENU):
        if abs(my - item_y(i)) < GAP / 2 - 4 and abs(mx - SCREEN_W / 2) < text_width(m, SIZE) / 2 + 40:
            return i
    return None


def choose(i):
    sound.pause_all(False)
    sound.play('menu_ok' if i else 'pause')
    game_framework.pop_mode()               # 일시 정지 화면을 닫고
    if i == 1:
        play_mode.new_game()                # 스테이지 1 부터 0점으로 (이번 판 기록은 남기지 않음)
    elif i == 2:
        play_mode.to_title()                # 타이틀로 (이번 판 기록은 남기지 않음)
    # 0: 그대로 이어서


def handle_events():
    global sel
    before = sel
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN:
            if e.key == SDLK_ESCAPE:
                choose(0)                   # ESC 를 한 번 더 누르면 이어서
            elif e.key in (SDLK_UP, SDLK_w):
                sel = (sel - 1) % len(MENU)
            elif e.key in (SDLK_DOWN, SDLK_s):
                sel = (sel + 1) % len(MENU)
            elif e.key in (SDLK_RETURN, SDLK_SPACE, SDLK_KP_ENTER):
                choose(sel)
        elif e.type == SDL_MOUSEMOTION:
            i = hit(e.x, SCREEN_H - 1 - e.y)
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
    t += game_framework.frame_time          # 게임 화면은 멈춰 있음 (play_mode 를 갱신하지 않음)


def draw():
    clear_canvas()
    play_mode.draw_world()                  # 멈춘 게임 화면 위에
    dim.opacify(0.7)
    dim.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
    dim.opacify(1.0)
    center(font(64), SCREEN_W / 2, SCREEN_H - 170, '일시 정지', (255, 214, 120), 64)
    for i, m in enumerate(MENU):
        y = item_y(i)
        if i == sel:
            center(font(SIZE), SCREEN_W / 2, y, m, (255, 220, 110), SIZE)
            w = text_width(m, SIZE)
            center(font(SIZE), SCREEN_W / 2 - w / 2 - 30 + 3 * (int(t * 6) % 2), y, '▶', (255, 140, 80), SIZE)
        else:
            center(font(SIZE), SCREEN_W / 2, y, m, (210, 195, 175), SIZE)
    center(font(20), SCREEN_W / 2, item_y(len(MENU)) - 20, 'ESC: 이어서   ↑↓·마우스: 고르기   Enter·클릭: 결정   (나가면 이번 판 기록은 남지 않음)',
           (190, 175, 160), 20, edge=False)
    update_canvas()
