"""적 스프라이트 시트 (무법자 도둑, 갱단원, 다이너마이트 광부, 떠돌이 약장수, 보스). 모두 오른쪽을 보는 그림이고 왼쪽은 뒤집어 그림.
(파일, 칸 크기, 열 수, 프레임 수, 발 위치, 반복, 배율)  — 배율은 서 있는 키를 보안관(약 256px)에 맞춘 값"""
from sprite import SpriteSheet

_SPECS = {
    'thief': {
        'walk_front': ('walk_front.png', 170, 266, 8, 29, (65, 257), True, 1.016),
        'walk_side': ('walk_side.png', 172, 260, 8, 32, (108, 257), True, 1.016),
        'walk_back': ('walk_back.png', 164, 266, 8, 34, (94, 258), True, 1.032),
        'steal': ('steal.png', 218, 262, 8, 24, (109, 260), False, 1.004),
        'death': ('death.png', 344, 280, 8, 39, (139, 263), False, 1.004),
    },
    'grunt': {
        'walk_front': ('walk_front.png', 162, 270, 8, 28, (80, 261), True, 1.0),
        'walk_side': ('walk_side.png', 130, 268, 8, 28, (71, 263), True, 1.0),
        'walk_back': ('walk_back.png', 160, 270, 8, 20, (77, 264), True, 1.004),
        'attack': ('attack.png', 258, 284, 8, 49, (147, 281), False, 1.004),
        'death': ('death.png', 228, 260, 8, 38, (115, 256), False, 1.004),
    },
    # 다이너마이트 광부·떠돌이 약장수: 같은 캐릭터의 동작끼리 키(모자 꼭대기)를 옆 걷기에 맞춘 배율,
    # 발 위치 x 는 머리(광부는 안전모) 가운데에 맞춤 → 동작이 바뀌어도 키·위치가 튀지 않음
    'miner': {
        'walk_front': ('walk_front.png', 192, 266, 8, 28, (110, 257), True, 1.01),
        'walk_side': ('walk_side.png', 206, 264, 8, 25, (88, 259), True, 1.0),
        'walk_back': ('walk_back.png', 190, 268, 8, 24, (123, 265), True, 0.984),
        'throw': ('throw.png', 280, 294, 8, 57, (154, 291), False, 0.996),
        'death': ('death.png', 260, 270, 8, 37, (102, 256), False, 0.996),
    },
    'peddler': {
        'walk_front': ('walk_front.png', 176, 264, 8, 29, (82, 257), True, 0.996),
        'walk_side': ('walk_side.png', 150, 258, 8, 28, (58, 256), True, 1.0),
        'walk_back': ('walk_back.png', 196, 268, 8, 33, (98, 261), True, 1.0),
        'spray': ('spray.png', 288, 288, 8, 91, (97, 267), False, 1.0),
        'death': ('death.png', 272, 264, 8, 48, (110, 257), False, 1.0),
    },
    # 갱단 두목 "UI 수집가": 같은 캐릭터 동작끼리 키(모자 꼭대기)를 옆 걷기에 맞춘 배율, 발 위치 x 는 모자 가운데
    # (사격·끌어당기기 그림은 15% 작게, 기 모으기 그림은 홀쭉하게 그려져 있어 배율·가로 늘림으로 맞춤)
    'boss': {
        'walk_side': ('walk_side.png', 216, 264, 8, 34, (100, 262), True, 1.0),
        'walk_front': ('walk_front.png', 218, 270, 8, 33, (99, 261), True, 1.024),
        'walk_back': ('walk_back.png', 217, 266, 8, 30, (104, 261), True, 1.02),  # 몸이 홀쭉하게 그려져 가로 1.22배로 늘려 저장
        'shoot': ('shoot.png', 384, 224, 8, 61, (95, 221), False, 1.19),  # 기본 공격: 쌍권총 3발 (원본 7초 → 2.5초, 그려진 총알 제거)
        'magic': ('magic.png', 384, 278, 8, 51, (168, 250), False, 1.184),  # 페이즈 1: UI 끌어당기기 (6.7초 → 2.1초)
        'whistle': ('whistle.png', 300, 274, 8, 44, (154, 266), False, 1.02),  # 페이즈 2: 휘파람으로 부하 소환 (7.1초 → 1.8초)
        'charge_start': ('charge_start.png', 432, 312, 8, 26, (170, 280), False, 1.036),  # 페이즈 3: 웅크리며 기 모으기 시작
        'charge': ('charge.png', 432, 312, 8, 79, (170, 280), True, 1.036),  # 페이즈 3: 기 모으기 반복 (끝과 처음이 이어짐)
        'charge_end': ('charge_end.png', 432, 312, 8, 20, (170, 280), False, 1.036),  # 페이즈 3: 기를 거두고 일어섬
        'death': ('death.png', 270, 288, 8, 49, (120, 257), False, 1.034),  # 쓰러짐 (4초 → 2초)
        'energy_blast': ('energy_blast.png', 422, 278, 8, 92, (175, 275), False, 1.118),  # 페이즈 3: 에너지파 발사 (기 모으기 반복 13·49번 장면에서 이어짐, 41번 장면에서 발사, 끝나면 기를 거두는 동작 5번 장면부터 이어서 일어섬)
        # 날아가는 에너지탄과 폭발 (캐릭터와 따로 그림, 배율은 크기 조절용)
        'fireball': ('fireball.png', 384, 216, 8, 51, (192, 107), True, 1.6),
        'explosion': ('explosion.png', 384, 218, 8, 89, (192, 108), False, 1.6),
    },
}

_cache = {}


def load(who):
    """who: 'thief', 'grunt', 'miner', 'peddler', 'boss'. 같은 시트는 한 번만 불러와 모든 적이 함께 씀"""
    if who not in _cache:
        _cache[who] = {name: SpriteSheet(f'resources/{who}/{f}', w, h, cols, n, anchor, loop=loop, size=size)
                       for name, (f, w, h, cols, n, anchor, loop, size) in _SPECS[who].items()}
    return _cache[who]
