"""화면 글자 도우미: 갈무리 폰트 너비 어림, 가운데 맞추기, 테두리 글자"""


def text_width(text, size):
    """갈무리 폰트 대략 너비: 한글은 글자 크기만큼, 영문·숫자·기호는 절반"""
    return sum(size if ord(ch) > 0x2E80 else size * 0.5 for ch in text)


def outlined(font, x, y, text, color, edge=(30, 14, 8), w=2):
    for ox, oy in ((-w, 0), (w, 0), (0, -w), (0, w), (-w, -w), (w, w), (-w, w), (w, -w)):
        font.draw(x + ox, y + oy, text, edge)
    font.draw(x, y, text, color)


def center(font, cx, y, text, color, size, edge=True):
    x = cx - text_width(text, size) / 2
    if edge:
        outlined(font, x, y, text, color)
    else:
        font.draw(x, y, text, color)
