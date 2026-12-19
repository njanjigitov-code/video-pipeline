"""Точные клики по скриншоту.

Проблема: Claude уменьшает большие картинки (экран 1920x1080 он видит примерно как 1456x819)
и называет координаты по уменьшенной картинке, а мышь кликает по настоящему экрану —
клики уходят мимо кнопок.

Решение: скриншот сами уменьшаем до ширины SHOT_WIDTH, рисуем сетку с подписями координат
и красный кружок там, куда был последний клик. Claude называет координаты по этой картинке,
а click_mouse пересчитывает их в настоящие пиксели экрана."""
import time
from pathlib import Path

import pyautogui
from PIL import Image, ImageDraw

SHOT_PATH = Path(r"E:\JARVIS\screen.png")
SHOT_WIDTH = 1280      # ширина картинки, которую видит Claude
GRID = 100             # шаг сетки в пикселях картинки
DRAW_GRID = True

_scale = None          # во сколько раз настоящий экран больше картинки
_last_click = None     # координаты последнего клика (в пикселях картинки)


def _get_scale():
    global _scale
    if _scale is None:
        w, _h = pyautogui.size()
        _scale = w / SHOT_WIDTH
    return _scale


def make_shot(path=SHOT_PATH):
    global _scale
    time.sleep(0.5)
    img = pyautogui.screenshot()
    real_w, _ = pyautogui.size()
    # скриншот может быть в физических пикселях, а клики — в логических: считаем от логических
    _scale = real_w / SHOT_WIDTH
    h = round(img.height * SHOT_WIDTH / img.width)
    img = img.convert("RGB").resize((SHOT_WIDTH, h), Image.LANCZOS)
    if DRAW_GRID:
        d = ImageDraw.Draw(img, "RGBA")
        for x in range(GRID, SHOT_WIDTH, GRID):
            d.line([(x, 0), (x, h)], fill=(255, 0, 255, 60), width=1)
            d.text((x + 2, 2), str(x), fill=(255, 0, 255, 220))
        for y in range(GRID, h, GRID):
            d.line([(0, y), (SHOT_WIDTH, y)], fill=(255, 0, 255, 60), width=1)
            d.text((2, y + 2), str(y), fill=(255, 0, 255, 220))
    if _last_click:
        d = ImageDraw.Draw(img, "RGBA")
        x, y = _last_click
        d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(255, 0, 0, 255), width=3)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return img.size


def analyze_screen() -> str:
    make_shot()
    return f"IMG:{SHOT_PATH}"


def click_mouse(x: int, y: int, double: bool = False, button: str = "left") -> str:
    global _last_click
    s = _get_scale()
    rx, ry = round(int(x) * s), round(int(y) * s)
    if double:
        pyautogui.doubleClick(rx, ry, button=button)
    else:
        pyautogui.click(rx, ry, button=button)
    _last_click = (int(x), int(y))
    return (f"Кликнул в ({x}, {y}) по скриншоту. На следующем скриншоте это место "
            f"отмечено красным кружком — проверь, туда ли попал.")


def move_mouse(x: int, y: int) -> str:
    s = _get_scale()
    pyautogui.moveTo(round(int(x) * s), round(int(y) * s), duration=0.2)
    return f"Навёл мышь на ({x}, {y})."


TOOLS = [
    {"name": "analyze_screen",
     "description": ("Посмотреть на экран. Картинка шириной 1280 пикселей с сеткой: розовые линии "
                     "каждые 100 пикселей с подписями координат. Красный кружок — место последнего клика."),
     "input_schema": {"type": "object", "properties": {}, "required": []}},
    {"name": "click_mouse",
     "description": ("Клик мышью. Координаты x, y — в пикселях последнего скриншота analyze_screen "
                     "(по сетке), целься в центр кнопки. double=true — двойной клик, button='right' — правый."),
     "input_schema": {"type": "object", "properties": {
         "x": {"type": "integer"}, "y": {"type": "integer"},
         "double": {"type": "boolean"}, "button": {"type": "string", "enum": ["left", "right"]}},
         "required": ["x", "y"]}},
    {"name": "move_mouse",
     "description": "Навести мышь (без клика), координаты по скриншоту — например чтобы появилось меню.",
     "input_schema": {"type": "object", "properties": {
         "x": {"type": "integer"}, "y": {"type": "integer"}}, "required": ["x", "y"]}},
]
