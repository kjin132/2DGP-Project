from pico2d import open_canvas, close_canvas
import game_framework
import title_mode
from config import SCREEN_W, SCREEN_H

open_canvas(SCREEN_W, SCREEN_H)
game_framework.run(title_mode)
close_canvas()
