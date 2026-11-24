"""스테이지 클리어 / 게임 오버 화면: 게임 화면 위에 어둡게 덮고 결과를 보여 줌"""
from pico2d import *
import game_framework
import play_mode
import rank_mode
from text_util import center
from config import SCREEN_W, SCREEN_H

font = None
big = None
dim = None
info = {}           # play_mode 가 채워 줌: kind('clear'/'gameover'), score, lines
t = 0.0             # 이 화면이 뜬 뒤 흐른 시간
SHOW_AT = 1.3       # 게임 오버: 쓰러지는 모습이 보이도록 이만큼 뒤부터 어두워지며 글자가 나옴
FADE = 0.6


def init():
    global font, big, dim, t
    t = 0.0
    font = load_font('resources/font/Galmuri11.ttf', 26)
    big = load_font('resources/font/Galmuri11.ttf', 64)
    dim = load_image('resources/ui/dim.png')
    show_cursor()


def finish():
    pass


def handle_events():
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN and e.key == SDLK_ESCAPE and shown() >= 1:
            game_framework.pop_mode()
            play_mode.to_title()                      # 타이틀로
        elif e.type == SDL_KEYDOWN and e.key == SDLK_TAB and shown() >= 1 and info.get('over'):
            rank_mode.highlight, rank_mode.over_game = info.get('record'), True
            game_framework.push_mode(rank_mode)       # 순위표 (방금 기록 강조)
        elif e.type == SDL_KEYDOWN and e.key in (SDLK_RETURN, SDLK_r, SDLK_KP_ENTER) and shown() >= 1:
            game_framework.pop_mode()                 # 결과 화면 닫고
            if info.get('next'):
                play_mode.next_stage()                # 클리어: 다음 스테이지 (점수는 이어서)
            else:
                play_mode.new_game()                  # 게임 오버·마지막 클리어: 처음부터


def shown():
    """결과 표시가 얼마나 나타났는지 0~1. 클리어는 바로, 게임 오버는 쓰러진 뒤 서서히"""
    if info.get('kind') != 'gameover':
        return 1.0
    return min(1.0, max(0.0, (t - SHOW_AT) / FADE))


def update():
    global t
    t += game_framework.frame_time
    if info.get('kind') == 'gameover':
        play_mode.update_world()          # 게임 오버 뒤에도 맵은 계속 움직임 (쓰러지는 동작, 돌아다니는 적)


def text_width(text, size):
    """갈무리 폰트 대략 너비: 한글은 글자 크기만큼, 영문·숫자·기호는 절반"""
    return sum(size if ord(ch) > 0x2E80 else size * 0.5 for ch in text)


def center_text(f, y, text, color, size):
    f.draw(SCREEN_W / 2 - text_width(text, size) / 2, y, text, color)


def draw():
    clear_canvas()
    play_mode.draw_world()
    k = shown()
    if k <= 0:
        update_canvas()
        return
    dim.opacify((0.45 if info.get('kind') == 'gameover' else 0.65) * k)   # 게임 오버는 뒤가 잘 보이게 덜 어둡게
    dim.draw(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H)
    if k < 0.5:
        update_canvas()
        return
    if info.get('kind') == 'clear':
        center_text(big, SCREEN_H / 2 + 120, 'GAME CLEAR' if info.get('over') else 'STAGE CLEAR', (255, 220, 120), 64)
        center_text(font, SCREEN_H / 2 + 75, info.get('stage', ''), (230, 210, 170), 26)
        y = SCREEN_H / 2 + 30
    else:                                   # 화면 가운데 쓰러진 보안관을 가리지 않게 위쪽에
        center_text(big, SCREEN_H / 2 + 215, 'GAME OVER', (230, 70, 60), 64)
        y = SCREEN_H / 2 + 160
    for line in info.get('lines', []):
        color = (255, 215, 100) if line.startswith('최종 점수') else (255, 240, 210)   # 최종 점수는 금색
        center_text(font, y, line, color, 26)
        y -= 40
    if info.get('over'):
        draw_record(y)
    if info.get('next'):
        guide = 'Enter: 다음 스테이지   ESC: 타이틀'
    else:
        guide = 'Enter: 다시 하기   Tab: 순위표   ESC: 타이틀'
    center_text(font, 80, guide, (200, 190, 170), 26)
    update_canvas()


def draw_record(y):
    """게임이 끝났을 때: 클리어 랭크와 새 기록 (PRD 2.9)"""
    g = info.get('grade', '-')
    if g != '-':
        pop = min(1.0, max(0.0, (t - 0.4) / 0.3))          # 랭크 글자가 커지며 나타남
        if pop > 0:
            size = int(110 * (1.6 - 0.6 * pop))
            color = {'S': (255, 215, 90), 'A': (255, 160, 90), 'B': (150, 210, 255)}.get(g, (220, 220, 220))
            f = rank_font(size)
            center(f, SCREEN_W / 2 + 470, SCREEN_H / 2 + 40, g, color, size)        # 결과 글자들 오른쪽에 크게
            center(font, SCREEN_W / 2 + 470, SCREEN_H / 2 - 40, '랭크', (230, 210, 170), 26)
    place = info.get('place')
    if place:
        if int(t * 3) % 2 == 0 or t > 3:
            center(font, SCREEN_W / 2, y - 10, f'NEW RECORD!  순위표 {place}위', (255, 120, 90), 26)


_rank_fonts = {}


def rank_font(size):
    size = max(40, size // 10 * 10)
    if size not in _rank_fonts:
        _rank_fonts[size] = load_font('resources/font/Galmuri11.ttf', size)
    return _rank_fonts[size]


def pause():
    pass


def resume():
    pass
