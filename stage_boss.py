"""보스 스테이지: 갱단 두목 "UI 수집가"의 결투장 (맵 그림 한 장, 1920 x 1072)
아래쪽 협곡 입구로 들어와, 왕좌 앞에 선 두목과 싸움. 출구는 없고 두목을 쓰러뜨리면 클리어 (PRD 2.2.4, 2.7).
좌표는 맵 그림 픽셀과 같고 아래가 0. (맵 그림 기준 y 를 쓰려면 1072 - y)"""

NAME = '보스  갱단 두목 "UI 수집가"'
FOLDER = 'resources/map/boss'
ITEM_DURABILITY = True
IS_BOSS = True
H = 1072


def _p(x, img_y):
    """맵 그림 좌표(위가 0) → 게임 좌표(아래가 0)"""
    return x, H - img_y


PLAYER_START = _p(960, 905)            # 협곡 입구 바로 안쪽
BOSS_START = _p(960, 330)              # 왕좌 앞

TUMBLEWEEDS = True
# 횃불 불꽃 자리 (불티가 떠오름)
EMBER_SPOTS = [_p(390, 200), _p(563, 150), _p(721, 118), _p(1208, 118), _p(1366, 150), _p(1541, 200)]


def build_items():
    """UI 5종: HP 바만 들어오자마자 집을 수 있고, 나머지는 결투장 곳곳에"""
    return [('hp', *_p(880, 880)),
            ('ammo', *_p(260, 620)),
            ('crosshair', *_p(1700, 700)),
            ('minimap', *_p(640, 250)),
            ('score', *_p(1280, 270))]


def build_pedestals():
    return [_p(760, 770), _p(1200, 770), _p(1620, 560)]


def build_grunts():
    return []


def build_miners():
    return []


def build_peddlers():
    return []


# 출구는 없음. 소환된 도둑만 이 협곡 입구로 달아남
EXIT_CANDIDATES = [(*_p(960, 1030), '협곡 입구')]
THIEF_SPAWNS = []

# 두목이 휘파람으로 부하를 부르는 자리 (결투장 가장자리)
SUMMON_SPOTS = [_p(260, 560), _p(250, 800), _p(650, 265), _p(1250, 230), _p(1680, 650),
                _p(1560, 900), _p(420, 880), _p(1650, 480)]
