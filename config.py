SCREEN_W, SCREEN_H = 1280, 720
ZOOM = 2.0                 # 카메라 확대 배율 (월드 1px → 화면 2px)
TITLE = 'Lost Interface'

# 캐릭터
CHAR_SCALE = 0.3           # 시트 원본 키 약 256px → 화면 약 77px
PLAYER_SPEED = 220         # px/s
WALK_CADENCE = 2.4         # 기본 속도로 걸을 때 1초에 걷기 동작이 도는 횟수 (한 바퀴 = 두 걸음). 세 방향 모두 같음
DASH_TIME = 0.28           # 대시 지속 시간 (이 동안 무적)
DASH_SPEED = 3.2           # 기본 속도의 배수
DASH_COOLDOWN = 3.0        # 대시 후 다시 쓰기까지 걸리는 시간 (초)

# 사격
BULLET_SPEED = 900
BULLET_LIFE = 1.2
BULLET_SIZE = (8, 16)      # 화면에 그릴 총알 크기
MAX_AMMO = 9
RELOAD_TIME = 1.2
FIRE_INTERVAL = 0.25
BULLET_DAMAGE = 10
ENEMY_UI_DROP_CHANCE = 0.05   # 적이 맞을 때마다 적 UI 를 떨어뜨릴 확률 (PRD 2.4)

# UI 오브젝트
ITEM_WORLD_SIZE = 64       # 바닥에 놓인 UI 의 긴 변 길이 (px)
PICK_RANGE = 70            # E 키가 닿는 거리
WEIGHT_SPEED = (1.0, 0.9, 0.75)   # 들고 있는 UI 0/1/2개일 때 이동 속도 배율 (PRD 2.2)

# 플레이어 체력
MAX_HP = 150
DANGER_HP = 30             # 이 아래면 위험 상태 (HP 바가 없으면 화면 가장자리가 붉어짐)
HURT_INVINCIBLE = 0.8      # 맞은 뒤 잠깐 무적 (연속으로 맞지 않게)
HURT_DROP_CHANCE = 0.15    # 맞으면 들고 있던 UI 하나를 떨어뜨릴 확률 (PRD 2.2)
EAT_AMOUNT = 25            # UI 를 먹으면 회복(또는 적·가짜 UI 면 감소)하는 체력

# 적 공통 (PRD 2.5)
ENEMY_SPEED_MUL = 1.2      # 적은 보안관 기본 속도보다 빠름
MINION_SPEED_MUL = 0.7     # 단, 두목이 휘파람으로 부른 부하는 어떤 걸음이든 보안관보다 느림 (UI 두 개 들었을 때 0.75 보다도)
HIT_SLOW_MUL = 0.5         # 맞으면 잠시 느려짐
HIT_SLOW_TIME = 1.5
NOTICE_DIST = 220          # 이 거리 안에 들어와야 보안관을 알아채고 쫓기 시작 (월드 px, 화면 반쯤)
VIEW_DIST = 380            # 쫓는 중에는 이 거리까지 보임 (이보다 멀어지면 놓침)
VIEW_ANGLE = 120           # 시야 각도 (도)
SENSE_DIST = 170           # 이 거리 안이면 등 뒤에 있어도 기척으로 알아챔 (건물 너머는 제외)

# 갱단원 근접 공격
GRUNT_DAMAGE = 12
GRUNT_REACH = 58           # 이 거리 안(가로)에 들어오면 칼을 휘두름
GRUNT_ATTACK_SPEED = 2.0   # 공격 동작 재생 배속
GRUNT_HIT_FRAME = 21       # 칼이 앞으로 나가는 장면 (이때 맞음)
GRUNT_ATTACK_COOL = 0.6    # 한 번 휘두른 뒤 쉬는 시간

# 다이너마이트 광부 (PRD 2.5 Breaker)
MINER_THROW_RANGE = 360    # 이 거리 안이면 다이너마이트를 던짐
MINER_AWARE_DIST = 560     # 이 거리 안의 거치대 UI 는 (보이지 않아도) 노리고 다가감
MINER_THROW_COOL = 2.4     # 한 번 던진 뒤 쉬는 시간
MINER_RELEASE_FRAME = 30   # 던지기 시트에서 손을 떠나는 장면
DYNAMITE_FUSE = 0.45       # 떨어진 뒤 터지기까지 (피할 틈)
DYNAMITE_RADIUS = 110      # 폭발 범위
DYNAMITE_UI_DAMAGE = 40    # 범위 안 UI 내구도 피해
DYNAMITE_DAMAGE = 20       # 범위 안 보안관 피해

# 무법자 도둑
THIEF_STEAL_SPEED = 1.6    # 훔치는 동작 재생 배속 (약 0.6초)
THIEF_FLEE_MUL = 1.15      # 훔친 뒤 도망갈 때는 더 빠름
THIEF_FIRST_DELAY = 20     # 스테이지 시작 뒤 첫 도둑이 나타나기까지 (초). 출구를 서둘러 찾아도 도둑 추격은 한 번쯤 겪게
THIEF_INTERVAL = 35        # 도둑이 사라진 뒤 다음 도둑까지
THIEF_SPAWN_MIN_DIST = 700 # 보안관과 이만큼은 떨어진 곳에서 나타남

# UI 던지기 (Q)
THROW_SPEED = 650
THROW_RANGE = 420          # 이만큼 날아가면 떨어져 부서짐
THROW_DAMAGE = 35          # 총알 3~4발 정도의 강한 공격

# 보스 갱단 두목 "UI 수집가" (PRD 2.7)
BOSS_HP = 1000
BOSS_SCALE = 1.25          # 다른 캐릭터보다 크게
BOSS_RANGE = 270           # 보안관과 이 거리를 유지하며 옆으로 돌며 싸움
BOSS_BULLET_SPEED = 560    # 보안관 총알보다 느려서 보고 피할 수 있음
BOSS_BULLET_DAMAGE = 8
BOSS_DROP_CHANCE = 0.06    # 맞을 때마다 빼앗아 간 UI 하나를 떨어뜨릴 확률 (던진 UI 에 맞으면 5배)
BOSS_PHASE_UI_CHANCE = 0.06   # 맞을 때마다 보스 페이즈 표시기를 떨어뜨릴 확률 (한 번만)
BOSS_PULL_RANGE = 560      # UI 끌어당기기가 닿는 거리 (벽 너머는 안 됨)
BOSS_BLAST_SPEED = 400     # 에너지탄 속도
BOSS_BLAST_DAMAGE = 35
BOSS_BLAST_RADIUS = 95
BOSS_BLAST_UI_DAMAGE = 35
BOSS_MAX_MINIONS = 4       # 소환한 부하가 동시에 이만큼까지
