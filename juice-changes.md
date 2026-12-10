# 타격감 연출 변경 기록

game-juice 스킬(github.com/m4bwav/game-juice, MIT)의 juice-apply 절차를 따라 넣은 연출. 수치는 모두 `juice.py` 에 있음.

## 2026-12-10 맞은 적 흰 번쩍임, 넉백, 쏠 때 화면 반동, 처치 연출

- 바꾼 파일: `juice.py`(새 파일), `enemy.py`, `boss.py`, `bullet.py`, `thrown_ui.py`, `fx.py`, `player.py`
- 스위치(`juice.py`): `FLASH`, `KNOCKBACK`, `CAMERA_KICK`, `KILL_FX`, 화면이 움직이는 연출만 끄는 `REDUCE_MOTION`
- 상수와 시작값

| 상수 | 값 | 뜻 |
|---|---|---|
| FLASH_TIME | 0.07초 | 맞은 적이 하얗게 번쩍이는 시간 (0.1초 이하) |
| FLASH_GAP | 0.34초 | 같은 적이 다시 번쩍이기까지 (1초에 3번 이하) |
| FLASH_ALPHA | 0.85 | 번쩍임 세기 |
| KNOCK_PX / KNOCK_TIME | 9px / 0.1초 | 맞으면 총알 방향으로 밀림 |
| KICK_PX / KICK_TIME | 4px / 0.12초 | 쏠 때 화면이 쏘는 반대쪽으로 밀렸다 돌아옴 |
| KILL_FLASH_TIME | 0.16초 | 처치: 흰 실루엣을 더 길게 |
| KILL_KNOCK_PX / KILL_KNOCK_TIME | 26px / 0.22초 | 처치: 튕겨 나가며 쓰러짐 |
| KILL_SHAKE_PX / KILL_SHAKE_TIME | 4px / 0.18초 | 처치: 짧은 화면 흔들림 (보통 타격에는 없음) |
| Boss.KNOCK_MUL | 0.35 | 두목은 덜 밀림. 두목이 쓰러질 때는 원래의 큰 흔들림만 |

- 흰 번쩍임은 흰색 사본 그림을 두지 않고(그래픽 메모리 절약), 번쩍이는 순간에만 화면 크기 임시 판에 그 장면을 옮겨 흰색으로 채워 덧그림. 임시 판을 못 만드는 컴퓨터에서는 예전처럼 반투명으로 번쩍임.
- 규칙(피해, 점수, 둔화)은 그대로. 넉백만 적의 위치를 몇 px 옮기며, 벽은 뚫지 않음.
- 되돌리기: 해당 스위치를 `False` 로. 모두 끄면 예전과 같음.
- 먼저 조절해 볼 것: 타격이 약하면 `KNOCK_PX`, 화면이 어지러우면 `KICK_PX` 를 줄이거나 `REDUCE_MOTION = True`.
