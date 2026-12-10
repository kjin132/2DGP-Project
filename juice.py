"""타격감 연출: 맞은 적이 하얗게 번쩍임, 넉백, 쏠 때 화면 반동, 처치 연출
수치는 game-juice 스킬(github.com/m4bwav/game-juice, MIT)의 시작값을 따름. 플레이해 보며 여기서만 조절.
연출만 바꾸고 규칙(피해·점수·충돌)은 건드리지 않음: 스위치를 모두 끄면 예전과 똑같이 동작"""
import ctypes
import sdl2
from pico2d import pico2d as _p
from config import SCREEN_W, SCREEN_H

# ---------- 스위치 ----------
FLASH = True           # 맞은 적이 하얗게 번쩍임 (끄면 예전처럼 잠깐 반투명)
KNOCKBACK = True       # 맞은 적이 총알 방향으로 밀림
CAMERA_KICK = True     # 쏠 때 화면이 쏘는 반대쪽으로 살짝 밀렸다 돌아옴
KILL_FX = True         # 처치한 한 발: 더 길게 번쩍이고 멀리 튕겨 나가며 화면이 짧게 흔들림
REDUCE_MOTION = False  # 화면이 움직이는 연출(반동·처치 흔들림)만 끔 (멀미가 나면)

# ---------- 수치 ----------
FLASH_TIME = 0.07      # 하얗게 번쩍이는 시간 (0.1초 이하가 좋음)
FLASH_GAP = 0.34       # 같은 적이 다시 번쩍이기까지 최소 간격 (번쩍임은 1초에 3번 이하)
FLASH_ALPHA = 0.85     # 번쩍임 세기 (1 이면 완전히 흰 실루엣)
KNOCK_PX = 9           # 맞으면 밀리는 거리 (월드 px, 한 걸음 안쪽: 서 있는 채로 미끄러져 보이지 않게)
KNOCK_TIME = 0.1       # 밀리는 데 걸리는 시간 (처음에 빠르고 끝에 느리게)
KICK_PX = 4            # 쏠 때 화면 반동 (월드 px, 2~6)
KICK_TIME = 0.12       # 반동이 돌아오는 시간 (0.08~0.15초)
KILL_FLASH_TIME = 0.16 # 처치: 흰 실루엣을 일반 타격보다 길게 (끝났다는 표시)
KILL_KNOCK_PX = 26     # 처치: 쓰러지며 튕겨 나가는 거리
KILL_KNOCK_TIME = 0.22
KILL_SHAKE_PX = 4      # 처치: 짧은 화면 흔들림 (보통 타격에는 흔들림 없음, 처치에만)
KILL_SHAKE_TIME = 0.18


def motion():
    """화면이 움직이는 연출을 해도 되는지"""
    return not REDUCE_MOTION


def ease_out(u):
    """처음엔 빠르고 끝에 느려짐 (0~1 → 0~1)"""
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 2


# ---------- 흰 실루엣 그리기 ----------
# 흰색 사본 그림을 따로 두면 그래픽 메모리가 두 배(이미 약 700MB)가 되므로,
# 번쩍이는 순간에만 화면 크기 임시 판에 그 장면을 옮겨 그린 뒤 색만 흰색으로 채워 덧그림
_board = None          # 임시 판 (화면 크기, 한 번만 만듦)
_board_ok = True       # 임시 판을 못 만드는 컴퓨터면 False (그때는 예전 반투명 번쩍임으로)


def _make_board():
    global _board, _board_ok
    tex = sdl2.SDL_CreateTexture(_p.renderer, sdl2.SDL_PIXELFORMAT_ARGB8888, sdl2.SDL_TEXTUREACCESS_TARGET,
                                 SCREEN_W, SCREEN_H)
    if not tex:
        _board_ok = False
        return
    sdl2.SDL_SetTextureBlendMode(tex, sdl2.SDL_BLENDMODE_BLEND)
    _board = _p.Image(tex)


def can_flash():
    if _board is None and _board_ok:
        _make_board()
    return _board is not None


def draw_white(sheet, frame, x, y, scale, flip, alpha):
    """sheet 의 frame 장면을 (x, y) 에 흰 실루엣으로 덧그림 (sheet.draw 와 같은 자리·크기)"""
    if not can_flash() or alpha <= 0:
        return
    r = _p.renderer
    mode = sdl2.SDL_BlendMode()
    sdl2.SDL_GetRenderDrawBlendMode(r, ctypes.byref(mode))
    rgba = [ctypes.c_uint8() for _ in range(4)]
    sdl2.SDL_GetRenderDrawColor(r, *[ctypes.byref(c) for c in rgba])
    sdl2.SDL_SetRenderTarget(r, _board.texture)
    sdl2.SDL_SetRenderDrawBlendMode(r, sdl2.SDL_BLENDMODE_NONE)
    sdl2.SDL_SetRenderDrawColor(r, 0, 0, 0, 0)
    sdl2.SDL_RenderClear(r)
    # 1) 장면을 색·투명도 그대로 옮김
    sdl2.SDL_SetTextureBlendMode(sheet.image.texture, sdl2.SDL_BLENDMODE_NONE)
    sheet.draw(frame, x, y, scale, flip)
    sdl2.SDL_SetTextureBlendMode(sheet.image.texture, sdl2.SDL_BLENDMODE_BLEND)
    # 2) 흰색을 더해 색만 흰색으로 (더하기는 투명도를 바꾸지 않아 모양이 그대로 남음)
    sdl2.SDL_SetRenderDrawBlendMode(r, sdl2.SDL_BLENDMODE_ADD)
    sdl2.SDL_SetRenderDrawColor(r, 255, 255, 255, 255)
    sdl2.SDL_RenderFillRect(r, None)
    sdl2.SDL_SetRenderTarget(r, None)
    sdl2.SDL_SetRenderDrawBlendMode(r, mode)
    sdl2.SDL_SetRenderDrawColor(r, *[c.value for c in rgba])
    _board.opacify(alpha)
    _board.draw(SCREEN_W / 2, SCREEN_H / 2)
