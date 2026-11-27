"""플레이어를 따라가는 카메라. 모든 월드 오브젝트는 (월드 좌표 - 카메라 좌표)로 그린다."""
from config import SCREEN_W, SCREEN_H, ZOOM
import fx

Z = ZOOM
VIEW_W, VIEW_H = SCREEN_W / Z, SCREEN_H / Z     # 화면에 보이는 월드 크기

x = 0.0
y = 0.0
map_w = SCREEN_W
map_h = SCREEN_H


def set_bounds(w, h):
    global map_w, map_h
    map_w, map_h = w, h


def snap(v):
    """화면 화소 한 칸(1/Z 월드 px) 단위로 맞춤: 정수 월드 좌표인 맵 조각·가림 조각은 늘 정수 화소에 그려짐"""
    return round(v * Z) / Z


def follow(tx, ty):
    """목표(플레이어)를 화면 가운데에 두되, 맵 밖은 보이지 않게 고정.
    예전처럼 월드 1px(=화면 Z px) 단위로 끊어 움직이면, 매끄럽게 움직이는 캐릭터와 배경이
    1px 씩 엇갈려 좌우로 걸을 때 화면이 떨려 보였음 → 화면 화소 단위로 따라감"""
    global x, y
    x = snap(min(max(tx - VIEW_W / 2, 0), max(0, map_w - VIEW_W)))
    y = snap(min(max(ty - VIEW_H / 2, 0), max(0, map_h - VIEW_H)))
    ox, oy = fx.offset()                                  # 화면 흔들림 (맵 가장자리에서는 밖이 보이지 않게 안쪽으로만)
    x = snap(min(max(x + ox, 0), max(0, map_w - VIEW_W)))
    y = snap(min(max(y + oy, 0), max(0, map_h - VIEW_H)))


def to_screen(wx, wy):
    """월드 → 화면 좌표. 정수 화소로 반올림 (버림이면 0.5 근처에서 캐릭터가 1px 씩 떨림)"""
    return round((wx - x) * Z), round((wy - y) * Z)


def to_world(sx, sy):
    return sx / Z + x, sy / Z + y
