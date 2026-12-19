import os
import subprocess
import time

import pyautogui

# Клавиатура для Джарвиса: печать любого текста (через буфер обмена — работает
# с русскими/кыргызскими буквами) и нажатие клавиш и сочетаний.

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

ALLOWED_KEYS = set(pyautogui.KEYBOARD_KEYS)
BLOCKED_COMBOS = {("win", "l")}   # не блокировать компьютер


def _set_clipboard(text: str) -> None:
    env = dict(os.environ, JARVIS_CLIP=text)
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $env:JARVIS_CLIP"],
        env=env, capture_output=True, creationflags=_NO_WINDOW, timeout=20,
    )


def type_text(text: str) -> str:
    """Печатает текст туда, где сейчас курсор (сначала кликни в нужное поле)."""
    if not text:
        return "Пустой текст — ничего не напечатано."
    _set_clipboard(text)
    time.sleep(0.2)
    pyautogui.hotkey("ctrl", "v")
    time.sleep(0.3)
    short = text if len(text) <= 80 else text[:80] + "..."
    return f"Напечатал текст ({len(text)} символов): {short}"


def press_keys(keys: str) -> str:
    """Нажимает клавишу или сочетание: 'enter', 'tab', 'esc', 'ctrl+a', 'shift+tab', 'alt+f4'."""
    parts = [k.strip().lower() for k in keys.replace(" ", "").split("+") if k.strip()]
    aliases = {"ввод": "enter", "return": "enter", "escape": "esc", "control": "ctrl",
               "del": "delete", "пробел": "space", "windows": "win"}
    parts = [aliases.get(p, p) for p in parts]
    if not parts:
        return "Не указаны клавиши."
    bad = [p for p in parts if p not in ALLOWED_KEYS]
    if bad:
        return f"Неизвестные клавиши: {', '.join(bad)}. Пример: enter, tab, ctrl+a."
    if tuple(parts) in BLOCKED_COMBOS:
        return "Это сочетание запрещено."
    if len(parts) == 1:
        pyautogui.press(parts[0])
    else:
        pyautogui.hotkey(*parts)
    time.sleep(0.2)
    return f"Нажал: {'+'.join(parts)}"


TOOLS = [
    {
        "name": "type_text",
        "description": (
            "Напечатать текст в поле, где сейчас стоит курсор (любой язык, длинный текст тоже). "
            "Сначала кликни в нужное поле через click_mouse. Чтобы заменить старый текст в поле — "
            "перед этим нажми press_keys 'ctrl+a'. В окне выбора файла: напечатай полный путь и нажми enter."
        ),
        "input_schema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
    },
    {
        "name": "press_keys",
        "description": (
            "Нажать клавишу или сочетание клавиш: 'enter', 'tab', 'esc', 'backspace', 'ctrl+a', "
            "'ctrl+c', 'shift+tab', 'alt+tab', 'pagedown'. Сочетания через +."
        ),
        "input_schema": {"type": "object", "properties": {"keys": {"type": "string"}}, "required": ["keys"]},
    },
]
