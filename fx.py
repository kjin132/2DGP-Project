"""화면 연출: 화면 흔들림, 느린 화면(슬로 모션), 멈춤 (컷인 동안)
게임 시간은 play_mode 가 scale() 을 곱해 진행하고, 연출 자체는 실제 시간(real_dt)으로 흐름"""
import math
import random
import camera

real_dt = 0.0
_shakes = []         # [세기(px), 남은 시간, 전체 시간]
_rumble = 0.0        # 이번 프레임만의 잔떨림 (기 모으기처럼 계속될 때 매 프레임 부름)
_slow = []           # [배속, 남은 시간]
_freeze = 0.0        # 남은 멈춤 시간


def reset():
    global _rumble, _freeze
    _shakes.clear()
    _slow.clear()
    _rumble = 0.0
    _freeze = 0.0


def shake(amp, time):
    """화면을 amp(px, 월드 기준) 세기로 time 초 동안 흔듦 (점점 약해짐)"""
    _shakes.append([amp, time, time])


def shake_at(x, y, amp, time, reach=700):
    """(x, y) 에서 일어난 일: 화면 가운데에서 멀수록 약하게, reach 밖이면 안 흔들림"""
    cx, cy = camera.x + camera.VIEW_W / 2, camera.y + camera.VIEW_H / 2
    d = math.hypot(x - cx, y - cy)
    k = max(0.0, 1 - d / reach)
    if k > 0:
        shake(amp * (0.35 + 0.65 * k), time)


def rumble(amp):
    """이번 프레임에 잔떨림 (계속되는 진동은 매 프레임 부름)"""
    global _rumble
    _rumble = max(_rumble, amp)


def slowmo(rate, time):
    """time 초(실제 시간) 동안 게임을 rate 배속으로"""
    _slow.append([rate, time])


def freeze(time):
    """time 초 동안 게임을 멈춤 (보스 컷인)"""
    global _freeze
    _freeze = max(_freeze, time)


def frozen():
    return _freeze > 0


def scale():
    if _freeze > 0:
        return 0.0
    return min((r for r, _ in _slow), default=1.0)


def update(dt):
    global real_dt, _freeze
    real_dt = dt
    for s in _shakes:
        s[1] -= dt
    _shakes[:] = [s for s in _shakes if s[1] > 0]
    for s in _slow:
        s[1] -= dt
    _slow[:] = [s for s in _slow if s[1] > 0]
    _freeze = max(0.0, _freeze - dt)


def offset():
    """이번 프레임 카메라를 밀 양 (정수 px)"""
    global _rumble
    amp = sum(a * (left / total) for a, left, total in _shakes) + _rumble
    _rumble = 0.0
    amp = min(amp, 14)
    if amp < 0.3:
        return 0, 0
    return int(round(random.uniform(-amp, amp))), int(round(random.uniform(-amp, amp) * 0.8))
