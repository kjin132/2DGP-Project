"""효과음·배경음악 (resources/sound, 모두 CC0 — 출처는 resources/sound/CREDITS.txt)

sound.play('shot')                 화면 소리 (늘 같은 크기)
sound.play_at('explosion', x, y)   맵 위 소리: 화면에서 멀수록 작게, 화면 밖 멀리면 안 들림
sound.music('stage')               배경음악 (같은 곡이면 이어서)

소리가 안 나는 컴퓨터(스피커 없음 등)에서는 아무 일도 하지 않음"""
import math
import os
import random
import time
from pico2d import load_wav, load_music
from pico2d import pico2d as _p
import camera

FOLDER = 'resources/sound/'
CHANNELS = 32              # 동시에 날 수 있는 효과음 수 (발소리·총소리·폭발이 겹쳐도 끊기지 않게)
SFX_VOLUME = 1.0           # 효과음 전체 크기 (0~1)
MUSIC_VOLUME = 0.45        # 배경음악 크기 (0~1, 효과음을 가리지 않게 작게)

# 소리마다 크기 (0~1). 같은 이름 뒤에 숫자가 붙은 파일(step0~3, hurt0~1)은 그중 하나를 골라 냄
VOLUME = {
    # 보안관
    'shot': 0.75, 'dry': 0.7, 'reload': 0.6, 'reload_done': 0.55, 'step': 0.28, 'dash': 0.5,
    'pickup': 0.6, 'install': 0.6, 'drop': 0.55, 'slot': 0.35, 'eat': 0.7, 'heal': 0.45,
    'throw': 0.6, 'shatter': 0.6, 'hurt': 0.8, 'death': 0.9, 'fall': 0.6,
    # 총알
    'bullet_wall': 0.3, 'bullet_flesh': 0.55,
    # 적
    'slash': 0.6, 'enemy_hurt': 0.45, 'enemy_death': 0.6, 'dyn_throw': 0.5, 'dyn_land': 0.5,
    'explosion': 0.9, 'spray': 0.5, 'steal': 0.7, 'poster': 0.7, 'escape': 0.7, 'coin': 0.55, 'broken': 0.7,
    # 두목
    'boss_shot': 0.7, 'magic': 0.7, 'charge': 0.7, 'blast_fire': 0.8, 'blast': 1.0, 'boss_roar': 0.8,
    'boss_death': 1.0, 'duel': 0.9, 'whistle': 0.55,
    # 화면
    'menu_move': 0.45, 'menu_ok': 0.6, 'pause': 0.5, 'sign': 0.55, 'combo': 0.45, 'combo_break': 0.45,
    'clear': 0.8, 'record': 0.7, 'heartbeat': 0.7, 'wind': 0.22, 'enemy_step': 0.14, 'fuse': 0.18, 'boss_dodge': 0.4,
}
VARIANTS = {'step': 4, 'hurt': 2}
FILES = {'enemy_step': 'step', 'fuse': 'spray', 'boss_dodge': 'dash'}      # 다른 이름으로 같은 파일을 씀 (적 발소리는 크기·간격을 따로)
MIN_GAP = 0.04             # 같은 소리가 이보다 짧은 간격으로 겹치면 한 번만 (산탄처럼 한 프레임에 여러 번 불려도 귀가 아프지 않게)
HEAR = 1.3                 # 화면 크기의 몇 배 거리까지 들리는지 (화면 안은 다 들림)

_wavs = {}
_last = {}
_playing = {}              # 채널 → 그 채널에서 마지막으로 낸 소리 이름 (다른 소리로 바뀐 채널을 잘못 끄지 않게)
_music = None
_music_name = None
_ready = None


def ready():
    """소리를 낼 수 있는지. 처음 부를 때 채널 수를 늘려 둠"""
    global _ready
    if _ready is None:
        _ready = bool(getattr(_p, 'audio_on', False))
        if _ready:
            from sdl2 import sdlmixer
            sdlmixer.Mix_AllocateChannels(CHANNELS)
            sdlmixer.Mix_ReserveChannels(1)                    # 0 번은 바람처럼 계속 나는 소리 전용
            sdlmixer.Mix_GroupChannels(1, CHANNELS - 1, 1)     # 나머지는 효과음 (1 번 묶음)
    return _ready


def _wav(name):
    if name not in _wavs:
        base = FILES.get(name, name)
        files = [f'{base}{i}' for i in range(VARIANTS[base])] if base in VARIANTS else [base]
        loaded = []
        for f in files:
            for ext in ('.wav', '.ogg'):
                if os.path.exists(FOLDER + f + ext):
                    try:
                        loaded.append(load_wav(FOLDER + f + ext))
                    except IOError:
                        pass
                    break
        _wavs[name] = loaded
    return _wavs[name]


def _channel_play(wav, volume, loops=0, ch=None):
    """크기는 채널에 줌 (같은 소리가 가까이·멀리서 동시에 나도 각자 크기로)"""
    from sdl2 import sdlmixer
    if ch is None:
        ch = sdlmixer.Mix_GroupAvailable(1)       # 비어 있는 효과음 채널에 크기를 먼저 정하고 재생
    if ch < 0:
        return -1                                 # 채널이 다 차면 이번 소리는 건너뜀
    sdlmixer.Mix_Volume(ch, max(0, min(128, int(128 * volume * SFX_VOLUME))))
    return sdlmixer.Mix_PlayChannel(ch, wav.wav, loops)


def play(name, volume=1.0):
    """화면 소리 (UI·보안관 자신). 실제로 재생한 채널 번호, 못 냈으면 -1"""
    if not ready():
        return -1
    now = time.time()
    if now - _last.get(name, 0.0) < MIN_GAP:
        return -1
    wavs = _wav(name)
    if not wavs:
        return -1
    _last[name] = now
    ch = _channel_play(random.choice(wavs), VOLUME.get(name, 1.0) * volume)
    _playing[ch] = name
    return ch


def heard(x, y):
    """맵 위 (x, y) 의 소리가 들리는 정도 0~1: 화면 안이면 1, 화면 밖으로 멀어질수록 줄어듦"""
    cx, cy = camera.x + camera.VIEW_W / 2, camera.y + camera.VIEW_H / 2
    dx = max(0.0, abs(x - cx) - camera.VIEW_W / 2) / (camera.VIEW_W * (HEAR - 1) + 1)
    dy = max(0.0, abs(y - cy) - camera.VIEW_H / 2) / (camera.VIEW_H * (HEAR - 1) + 1)
    return max(0.0, 1.0 - math.hypot(dx, dy))


def play_at(name, x, y, volume=1.0):
    k = heard(x, y)
    if k <= 0.02:
        return -1
    return play(name, volume * k)


def loop(name, volume=1.0):
    """계속 반복되는 소리 (바람 등, 한 번에 하나). 멈출 때 stop(채널)"""
    if not ready():
        return -1
    wavs = _wav(name)
    if not wavs:
        return -1
    ch = _channel_play(wavs[0], VOLUME.get(name, 1.0) * volume, -1, 0)
    _playing[ch] = name
    return ch


def stop(channel, name=None):
    """채널의 소리를 멈춤. name 을 주면 그 채널이 아직 그 소리를 내고 있을 때만"""
    if not ready() or channel is None or channel < 0:
        return
    from sdl2 import sdlmixer
    if name is not None and (_playing.get(channel) != name or not sdlmixer.Mix_Playing(channel)):
        return
    sdlmixer.Mix_HaltChannel(channel)


def stop_all():
    """효과음을 모두 멈춤 (장면이 바뀔 때)"""
    if ready():
        from sdl2 import sdlmixer
        sdlmixer.Mix_HaltChannel(-1)


def music(name, repeat=True):
    """배경음악. 이미 그 곡이 나오고 있으면 그대로 둠 (repeat=False 면 한 번만)"""
    global _music, _music_name
    if not ready() or name == _music_name:
        return
    stop_music()
    try:
        _music = load_music(f'{FOLDER}music/{name}.ogg')
    except IOError:
        return
    _music.set_volume(int(128 * MUSIC_VOLUME))
    if repeat:
        _music.repeat_play()
    else:
        _music.play()
    _music_name = name


def stop_music():
    global _music, _music_name
    if _music is not None:
        _music.stop()
    _music, _music_name = None, None


def pause_music(on):
    if _music is not None:
        _music.pause() if on else _music.resume()


def pause_all(on):
    """일시 정지 화면: 음악과 효과음(바람 등)을 멈췄다가 이어서"""
    if not ready():
        return
    from sdl2 import sdlmixer
    if on:
        sdlmixer.Mix_Pause(-1)
    else:
        sdlmixer.Mix_Resume(-1)
    pause_music(on)
