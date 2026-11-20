"""건물·소품의 윗부분을 캐릭터 위에 다시 그리는 조각들
맵 그림을 높이 띠로 나눠 둔 조각마다 '바닥에 닿는 높이(sort_y)'가 있어서,
캐릭터가 그보다 뒤(위쪽)에 있으면 조각이 캐릭터를 가린다.
  스테이지 1: overlay.json + overlay_N.png (미리 잘라 둔 조각)
  스테이지 2부터: collision.png 의 초록색 부분을 맵 그림에서 바로 잘라 만듦 (초록만 고치면 바로 반영)"""
import ctypes
import json
import os
import sdl2
from pico2d import load_image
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


STRIP = 128        # 초록 덩어리를 이 너비의 세로 띠로 나눔 (띠마다 바닥 높이가 달라도 자연스럽게 가리게)
_HI = bytes(255 if i >= 128 else 0 for i in range(256))
_LO = bytes(255 if i < 128 else 0 for i in range(256))


def _and(*bs):
    n = len(bs[0])
    v = int.from_bytes(bs[0], 'little')
    for b in bs[1:]:
        v &= int.from_bytes(b, 'little')
    return v.to_bytes(n, 'little')


def _green_pieces(folder):
    """collision.png 의 초록 부분 → (그림, x, y, w, h, sort_y) 목록 (게임 좌표, 아래가 0)"""
    info = json.load(open(f'{folder}/map.json'))
    H, c = info['h'], info['grid']
    cw, cols, rows = info['chunk_w'], info['cols'], info['rows']
    w, h, pitch, col = _read_png(f'{folder}/collision.png')
    # 초록 줄 마스크 (그림 위쪽이 0번 줄)
    def green_row(y):
        row = col[y * pitch:y * pitch + w * 4]
        return _and(row[1::4].translate(_HI), row[0::4].translate(_LO), row[2::4].translate(_LO),
                    row[3::4].translate(_HI))
    # 4px 칸 격자에서 초록 칸 찾기
    gw, gh = w // c, h // c
    cells = set()
    for gy in range(gh):
        m = green_row(gy * c + c // 2)
        for gx in range(gw):
            if m[gx * c + c // 2]:
                cells.add((gx, gy))
    if not cells:
        return []
    # 띠(STRIP) 단위로 묶고, 띠 안에서 이어진 덩어리마다 한 조각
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
        pieces.append((x0, y0, x1, y1))
    # 맵 그림 조각 읽기 (ground_열_행, 행 0 이 맵 아래쪽)
    ground = {}
    for i in range(cols):
        for j in range(rows):
            ground[(i, j)] = _read_png(f'{folder}/ground_{i}_{j}.png')
    tops = {}                                               # 행 j 조각의 그림 위쪽 기준 윗줄
    acc = 0
    for j in range(rows):
        acc += ground[(0, j)][1]
        tops[j] = H - acc

    def ground_row(y, x0, x1):
        """그림 위쪽 기준 y 줄의 x0~x1 RGBA"""
        j = next(k for k in range(rows) if tops[k] <= y)
        out = bytearray()
        x = x0
        while x < x1:
            i = x // cw
            gp, gd = ground[(i, j)][2], ground[(i, j)][3]
            e = min(x1, (i + 1) * cw)
            ry = y - tops[j]
            out += gd[ry * gp + (x - i * cw) * 4: ry * gp + (e - i * cw) * 4]
            x = e
        return out
    result = []
    for x0, y0, x1, y1 in pieces:
        pw, ph = x1 - x0, y1 - y0
        buf = bytearray()
        for y in range(y0, y1):
            px = ground_row(y, x0, x1)
            px[3::4] = green_row(y)[x0:x1]
            buf += px
        result.append((bytes(buf), x0, H - y1, pw, ph, H - y1))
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
        if not os.path.exists(f'{folder}/overlay.json'):
            self.buckets = {}
            for buf, x, y, w, h, sort_y in _green_pieces(folder):
                self.add(Piece(_texture(buf, w, h), [0, 0, 0, w, h, x, y, sort_y]))
            return
        meta = json.load(open(f'{folder}/overlay.json'))
        n = max(m[0] for m in meta) + 1
        atlases = [load_image(f'{folder}/overlay_{i}.png') for i in range(n)]
        self.buckets = {}
        for m in meta:
            self.add(Piece(atlases[m[0]], m))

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
