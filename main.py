from pico2d import open_canvas, close_canvas
from pico2d import pico2d as _p
from sdl2 import SDL_SetWindowBordered, SDL_SetWindowPosition, SDL_WINDOWPOS_CENTERED, SDL_FALSE
import game_framework
import window_bar
from config import SCREEN_W, SCREEN_H

open_canvas(SCREEN_W, SCREEN_H)
SDL_SetWindowBordered(_p.window, SDL_FALSE)          # 윈도우 제목 표시줄(흰 띠) 없이 게임 화면만
SDL_SetWindowPosition(_p.window, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED)   # 모니터 가운데에
window_bar.install()                                 # 대신 오른쪽 위에 최소화·확대/축소·닫기 버튼 (화면 모듈보다 먼저)
import title_mode                                    # noqa: E402  (창 버튼을 켠 뒤에 불러야 버튼 클릭을 가로챌 수 있음)
game_framework.run(title_mode)
close_canvas()
