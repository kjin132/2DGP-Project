"""순위표: 최종 점수 상위 10개를 ranking.json 에 저장 (PRD 2.9)
기록 = 점수, 랭크(S·A·B·C, 게임 오버는 '-'), 최대 콤보, 날짜. 이름은 받지 않음"""
import json
import time

FILE = 'ranking.json'
MAX = 10
RANKS = ((20000, 'S'), (12000, 'A'), (6000, 'B'), (0, 'C'))   # 클리어 랭크 기준 (PRD 2.9, 자동 플레이로 본 점수대에 맞춰 낮춤)


def grade(value, cleared):
    """클리어 랭크. 게임 오버는 '-'"""
    if not cleared:
        return '-'
    for need, r in RANKS:
        if value >= need:
            return r
    return 'C'


def load():
    """저장된 기록. 파일이 없거나 깨져 있으면 빈 순위표"""
    try:
        with open(FILE, encoding='utf-8') as f:
            data = json.load(f)
        rows = [r for r in data if isinstance(r, dict) and isinstance(r.get('score'), int)]
    except (OSError, ValueError):
        return []
    rows.sort(key=lambda r: -r['score'])
    return rows[:MAX]


def add(value, rank, max_combo):
    """새 기록을 넣고 저장. 10위 안에 들면 몇 위인지(1부터), 못 들면 None.
    같은 점수면 먼저 세운 기록이 위"""
    rows = load()
    row = {'score': int(value), 'rank': rank, 'max_combo': int(max_combo),
           'date': time.strftime('%Y-%m-%d %H:%M'), 'id': time.time()}
    place = sum(1 for r in rows if r['score'] >= row['score'])
    if place >= MAX:
        return None, rows
    rows.insert(place, row)
    rows = rows[:MAX]
    try:
        with open(FILE, 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    return place + 1, rows
