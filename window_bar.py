"""창 버튼: 테두리 없는 게임 창 오른쪽 위에 최소화 · 창 확대/축소 · 닫기

- 확대: 모니터를 꽉 채움 (게임 화면은 같은 비율로 늘어나고 남는 곳은 검은 띠). 축소: 원래 크기로 가운데에
- 게임 중에는 HUD(미니맵)를 가리지 않게 숨어 있다가, 마우스를 오른쪽 위 구석에 가져가면 나타남
- 최소화하면 게임 중일 때는 일시 정지 화면을 띄움 (내려 둔 사이에 맞지 않게)

main.py 가 install() 을 다른 화면 모듈보다 먼저 불러야 함: 모든 화면이 쓰는 get_events / update_canvas 를
여기서 감싸 버튼 클릭을 먼저 가로채고, 화면을 다 그린 뒤 버튼을 맨 위에 그림"""
import pico2d
from pico2d import pico2d as _p
from pico2d import load_image, SDL_QUIT, SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP, SDL_BUTTON_LEFT
import sdl2
import game_framework
from config import SCREEN_W, SCREEN_H

BTN_W, BTN_H = 40, 28          # 버튼 하나 크기 (게임 화면 px)
BUTTONS = ('min', 'max', 'close')
HOT_W, HOT_H = BTN_W * 3 + 40, BTN_H + 30    # 게임 중 이 구석에 마우스가 오면 버튼이 나타남
AUTO_HIDE = ('play_mode',)     # 버튼이 숨어 있는 화면 (HUD 를 가리지 않게)
FADE_SPEED = 6.0               # 나타나고 사라지는 빠르기 (1초에 투명도 변화)

images = {}
mouse = (-1, -1)               # 게임 화면 좌표 (아래가 0)
hover = None                   # 마우스가 올라간 버튼
pressed = None                 # 누르고 있는 버튼 (같은 버튼 위에서 떼야 실행)
alpha = 1.0
full = False                   # 창 확대 상태
_orig_get_events = None
_orig_update_canvas = None


def install():
    """창 버튼을 켬 (open_canvas 뒤, 화면 모듈을 import 하기 전에)"""
    global _orig_get_events, _orig_update_canvas
    if _orig_get_events is not None:
        return
    # 창 크기가 바뀌어도 게임 화면을 같은 비율로 늘려 그림. 마우스 이벤트 좌표도 SDL 이 게임 화면 좌표로 바꿔 줌
    sdl2.SDL_RenderSetLogicalSize(_p.renderer, SCREEN_W, SCREEN_H)
    _orig_get_events, _orig_update_canvas = _p.get_events, _p.update_canvas
    for m in (pico2d, _p):
        m.get_events = get_events
        m.update_canvas = update_canvas


def _load():
    if not images:
        for k in ('bar', 'hover', 'close_hover', 'min', 'max', 'restore', 'close'):
            images[k] = load_image(f'resources/ui/win_{k}.png')


def button_at(x, y):
    """게임 화면 좌표 (x, y) 에 있는 버튼 이름 (없으면 None)"""
    if y < SCREEN_H - BTN_H or x < SCREEN_W - BTN_W * len(BUTTONS):
        return None
    i = int((x - (SCREEN_W - BTN_W * len(BUTTONS))) // BTN_W)
    return BUTTONS[min(i, len(BUTTONS) - 1)]


def hidden():
    """지금 화면에서 버튼이 숨는지 (게임 중이고 마우스가 구석에 없으면)"""
    mode = game_framework.stack[-1].__name__ if game_framework.stack else ''
    in_corner = mouse[0] >= SCREEN_W - HOT_W and mouse[1] >= SCREEN_H - HOT_H
    return mode in AUTO_HIDE and not in_corner


def hovering():
    """마우스가 버튼 위에 있는지 (게임 중에도 이때는 윈도우 커서를 보여 줌)"""
    return hover is not None


def get_events():
    """버튼을 누르고 떼는 클릭은 여기서 처리하고 화면에는 넘기지 않음"""
    global mouse, hover, pressed
    out = []
    for e in _orig_get_events():
        if e.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            mouse = (e.x, SCREEN_H - 1 - e.y)
            hover = None if hidden() else button_at(*mouse)
        if e.type == SDL_MOUSEBUTTONDOWN and e.button == SDL_BUTTON_LEFT and hover:
            pressed = hover
            continue
        if e.type == SDL_MOUSEBUTTONUP and e.button == SDL_BUTTON_LEFT and pressed:
            act, pressed = pressed, None
            if act == hover:
                quit_event = press(act)
                if quit_event:
                    out.append(quit_event)
            continue
        out.append(e)
    return out


def press(name):
    """버튼 실행. 닫기는 각 화면이 원래 하던 대로 끝나도록 창 닫기(SDL_QUIT) 이벤트를 돌려줌"""
    global full
    import sound
    sound.play('menu_ok')
    win = _p.window
    if name == 'close':
        return pico2d.Event(SDL_QUIT)
    if name == 'min':
        sdl2.SDL_MinimizeWindow(win)
        top = game_framework.stack[-1] if game_framework.stack else None
        if top is not None and top.__name__ == 'play_mode':
            top.open_pause()                      # 내려 둔 사이 게임이 흘러가지 않게
    elif name == 'max':
        full = not full
        if full:
            sdl2.SDL_SetWindowFullscreen(win, sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP)
        else:
            sdl2.SDL_SetWindowFullscreen(win, 0)
            sdl2.SDL_SetWindowSize(win, SCREEN_W, SCREEN_H)
            sdl2.SDL_SetWindowPosition(win, sdl2.SDL_WINDOWPOS_CENTERED, sdl2.SDL_WINDOWPOS_CENTERED)
    return None


def draw():
    global alpha
    _load()
    want = 0.0 if hidden() else 1.0
    step = FADE_SPEED * max(game_framework.frame_time, 1 / 120)
    alpha = min(want, alpha + step) if alpha < want else max(want, alpha - step)
    if alpha <= 0.01:
        return
    left = SCREEN_W - BTN_W * len(BUTTONS)
    cy = SCREEN_H - BTN_H / 2
    parts = [('bar', left + BTN_W * len(BUTTONS) / 2)]
    for i, b in enumerate(BUTTONS):
        cx = left + BTN_W * i + BTN_W / 2
        if b == hover:
            parts.append(('close_hover' if b == 'close' else 'hover', cx))
        parts.append(('restore' if b == 'max' and full else b, cx))
    for key, cx in parts:
        img = images[key]
        img.opacify(alpha)
        img.draw(cx, cy)
        img.opacify(1.0)


def update_canvas():
    """화면이 다 그려진 뒤 맨 위에 버튼을 그리고 내보냄"""
    draw()
    _orig_update_canvas()
