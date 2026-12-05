"""순위표 화면: 상위 10개 기록 (타이틀 메뉴나 결과 화면에서 열림, PRD 2.9)"""
from pico2d import *
import game_framework
import sound
import ranking
from text_util import center, outlined
from config import SCREEN_W, SCREEN_H

highlight = None      # 강조할 기록의 id (방금 세운 새 기록), 결과 화면이 채워 줌
over_game = False     # 결과 화면 위에 열렸으면 뒤에 게임 화면을 그림

bg = dim = hl = big = font = small = None
rows = []
t = 0.0
COLS = (('순위', 250), ('점수', 400), ('랭크', 560), ('최대 콤보', 700), ('날짜', 880))
RANK_COLOR = {'S': (255, 215, 90), 'A': (255, 160, 90), 'B': (150, 210, 255), 'C': (200, 200, 200), '-': (170, 150, 140)}


def init():
    global bg, dim, hl, big, font, small, rows, t
    bg = load_image('resources/ui/title_bg.png')
    dim = load_image('resources/ui/dim.png')
    hl = load_image('resources/ui/bar_mid.png')
    big = load_font('resources/font/Galmuri11.ttf', 52)
    font = load_font('resources/font/Galmuri11.ttf', 26)
    small = load_font('resources/font/Galmuri11.ttf', 20)
    rows = ranking.load()
    t = 0.0
    show_cursor()


def finish():
    global highlight, over_game
    highlight, over_game = None, False


def pause():
    pass


def resume():
    pass


def handle_events():
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN and e.key in (SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE, SDLK_TAB, SDLK_KP_ENTER):
            sound.play('menu_ok')
            game_framework.pop_mode()
        elif e.type == SDL_MOUSEBUTTONDOWN:
            sound.play('menu_ok')
            game_framework.pop_mode()


def update():
    global t
    t += game_framework.frame_time


def draw():
    clear_canvas()
    if over_game:
        import play_mode
        play_mode.draw_world()
    else:
        bg.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
    dim.opacify(0.78)
    dim.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
    dim.opacify(1.0)
    center(big, SCREEN_W / 2, SCREEN_H - 80, '순위표', (255, 214, 120), 52)
    y = SCREEN_H - 160
    for name, x in COLS:
        center(small, x, y, name, (200, 180, 160), 20, edge=False)
    y -= 46
    if not rows:
        center(font, SCREEN_W / 2, SCREEN_H / 2, '아직 기록이 없습니다', (230, 215, 195), 26)
    for i, r in enumerate(rows):
        mine = highlight is not None and r.get('id') == highlight
        if mine:                                     # 방금 세운 기록 줄 강조
            hl.opacify(0.16 + 0.1 * (int(t * 3) % 2))
            hl.draw(SCREEN_W / 2, y, 860, 40)
        color = (255, 235, 150) if mine else (240, 228, 210)
        rk = r.get('rank', '-')
        vals = (f'{i + 1}', f'{r["score"]:,}', rk, f'{r.get("max_combo", 0)}', r.get('date', ''))
        for (name, x), v in zip(COLS, vals):
            c = RANK_COLOR.get(rk, color) if name == '랭크' else color
            center(font if name != '날짜' else small, x, y, v, c, 26 if name != '날짜' else 20, edge=mine)
        if mine:
            outlined(small, 1000, y, '◀ NEW', (255, 120, 90))
        y -= 44
    center(small, SCREEN_W / 2, 36, 'ESC·Enter·클릭: 돌아가기', (190, 175, 160), 20, edge=False)
    update_canvas()
