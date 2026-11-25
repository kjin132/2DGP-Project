"""건물·소품의 윗부분을 캐릭터 위에 다시 그리는 조각들
맵 그림을 높이 띠로 나눠 둔 조각마다 '바닥에 닿는 높이(sort_y)'가 있어서,
캐릭터가 그보다 뒤(위쪽)에 있으면 조각이 캐릭터를 가린다.
  모든 맵: overlay.png 하나 (맵 그림과 같은 크기). 캐릭터 위에 그릴 부분만 맵 그림 그대로 남기고 나머지는 투명.
  그림 편집기로 overlay.png 를 고치면 바로 반영됨 (충돌 그림 collision.png 와는 따로)"""
import ctypes
import os
import sdl2
import pico2d.pico2d as _p2
import camera
from collision import _read_png

BUCKET = 256        # 화면에 보이는 조각만 빨리 찾으려고 칸으로 나눠 둠


class Piece:
    __slots__ = ('atlas', 'ax', 'ay', 'w', 'h', 'x', 'y', 'sort_y')

    def __init__(self, atlas, m):
        _, self.ax, self.ay, self.w, self.h, self.x, self.y, self.sort_y = m
        self.atlas = atlas

    def update(self):
        pass

    def draw(self):
        Z = camera.Z
        sx, sy = camera.to_screen(self.x, self.y)
        self.atlas.clip_draw_to_origin(self.ax, self.ay, self.w, self.h, sx, sy, self.w * Z, self.h * Z)


STRIP = 128        # 덮는 덩어리를 이 너비의 세로 띠로 나눔 (띠마다 바닥 높이가 달라도 자연스럽게 가리게)
CELL = 4           # 덩어리를 찾을 때 쓰는 칸 크기 (px)
_NZ = bytes(0 if i == 0 else 255 for i in range(256))


def _or(*bs):
    n = len(bs[0])
    v = 0
    for b in bs:
        v |= int.from_bytes(b, 'little')
    return v.to_bytes(n, 'little')


def _overlay_pieces(folder):
    """overlay.png (맵 그림과 같은 크기, 캐릭터 위에 그릴 부분만 맵 그림 그대로, 나머지는 투명)
    → (그림, x, y, w, h, sort_y) 목록 (게임 좌표, 아래가 0).
    보이는 부분을 CELL 칸으로 나눠 STRIP 띠마다 이어진 덩어리 하나를 한 조각으로 만들고,
    그 덩어리의 맨 아래를 바닥 높이(sort_y)로 씀"""
    w, h, pitch, img = _read_png(f'{folder}/overlay.png')
    c = CELL
    gw, gh = w // c, h // c
    alpha = img[3::4]                                       # 줄마다 w 바이트 (pitch == w*4)
    cells = set()
    for gy in range(gh):
        rows = [alpha[(gy * c + k) * w:(gy * c + k + 1) * w].translate(_NZ) for k in range(c)]
        m = _or(*rows)                                      # 칸 높이 안 어느 줄이든 보이면
        m = _or(*(m[k::c][:gw] for k in range(c)))          # 칸 너비 안 어느 칸이든 보이면
        x = m.find(255)
        while x != -1:
            cells.add((x, gy))
            x = m.find(255, x + 1)
    pieces = []
    seen = set()
    sc = STRIP // c
    for start in sorted(cells):
        if start in seen:
            continue
        band = start[0] // sc
        comp, stack = [], [start]
        seen.add(start)
        while stack:
            gx, gy = stack.pop()
            comp.append((gx, gy))
            for nx, ny in ((gx + 1, gy), (gx - 1, gy), (gx, gy + 1), (gx, gy - 1)):
                if (nx, ny) in cells and (nx, ny) not in seen and nx // sc == band:
                    seen.add((nx, ny))
                    stack.append((nx, ny))
        x0 = min(p[0] for p in comp) * c
        x1 = (max(p[0] for p in comp) + 1) * c
        y0 = min(p[1] for p in comp) * c
        y1 = (max(p[1] for p in comp) + 1) * c
        pieces.append((x0, y0, x1, y1, set(comp)))
    result = []
    for x0, y0, x1, y1, comp in pieces:
        pw, ph = x1 - x0, y1 - y0
        buf = bytearray()
        for y in range(y0, y1):
            row = bytearray(img[y * pitch + x0 * 4:y * pitch + x1 * 4])
            gy = y // c
            for gx in range(x0 // c, x1 // c):            # 같은 사각형 안의 다른 덩어리 칸은 지움 (두 번 그리지 않게)
                if (gx, gy) not in comp:
                    o = (gx * c - x0) * 4
                    row[o:o + c * 4] = bytes(c * 4)
            buf += row
        result.append((bytes(buf), x0, h - y1, pw, ph, h - y1))
    return result


def _texture(buf, w, h):
    raw = ctypes.create_string_buffer(buf, len(buf))
    surf = sdl2.SDL_CreateRGBSurfaceWithFormatFrom(raw, w, h, 32, w * 4, sdl2.SDL_PIXELFORMAT_ABGR8888)
    tex = sdl2.SDL_CreateTextureFromSurface(_p2.renderer, surf)
    sdl2.SDL_SetTextureBlendMode(tex, sdl2.SDL_BLENDMODE_BLEND)
    sdl2.SDL_FreeSurface(surf)
    return _p2.Image(tex)


class OverlaySet:
    def __init__(self, folder):
        self.buckets = {}
        if not os.path.exists(f'{folder}/overlay.png'):
            return
        for buf, x, y, w, h, sort_y in _overlay_pieces(folder):
            self.add(Piece(_texture(buf, w, h), [0, 0, 0, w, h, x, y, sort_y]))

    def add(self, p):
        for bx in range(p.x // BUCKET, (p.x + p.w) // BUCKET + 1):
            for by in range(p.y // BUCKET, (p.y + p.h) // BUCKET + 1):
                self.buckets.setdefault((bx, by), []).append(p)

    def visible(self):
        l, b = camera.x, camera.y
        r, t = l + camera.VIEW_W, b + camera.VIEW_H
        seen = set()
        out = []
        for bx in range(int(l // BUCKET), int(r // BUCKET) + 1):
            for by in range(int(b // BUCKET), int(t // BUCKET) + 1):
                for p in self.buckets.get((bx, by), ()):
                    if id(p) in seen:
                        continue
                    seen.add(id(p))
                    if p.x < r and p.x + p.w > l and p.y < t and p.y + p.h > b:
                        out.append(p)
        return out
