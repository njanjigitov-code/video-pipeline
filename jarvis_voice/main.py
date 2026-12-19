import sys
from dotenv import load_dotenv
from rich.console import Console
from rich.prompt import Prompt

from core.brain import Brain
from llm.providers.claude import ClaudeProvider
from tools.system_info import get_system_info
from tools.computer_control import (
    open_website, take_screenshot, type_text, analyze_screen, 
    get_screen_size, click_mouse, scroll_mouse
)
from tools.files import read_file, write_file
from tools.shell import run_command
from tools.windows_os import minimize_window, maximize_window, close_window
from tools.voice import speak
from tools.ears import listen
from tools.voiceover import make_voiceover, TOOL as VOICEOVER_TOOL
from tools.keyboard_tools import type_text, press_keys, TOOLS as KEYBOARD_TOOLS

load_dotenv()
console = Console()

SYSTEM_PROMPT = (
    "Ты — J.A.R.V.I.S., продвинутый AI-ассистент с полным контролем над компьютером. "
    "Ты умеешь выполнять команды PowerShell, управлять окнами, файлами, мышью и экраном. "
    "Если пользователь просит запустить программу (например, калькулятор или блокнот), используй run_command (например, 'start calc'). "
    "Если просит свернуть или закрыть окно, используй инструменты управления окнами. "
    "Отвечай кратко, по делу."
)

# Стиль живого разговора — только для обычного режима (не для автопилота)
CHAT_STYLE = (
    " Ты разговариваешь с пользователем как живой собеседник, часто голосом. "
    "Говори тепло, просто и по-человечески, на «вы». Отвечай коротко: обычно одно-три предложения, "
    "как в разговоре, а не как в документе. Никаких списков, таблиц, звёздочек и смайликов — "
    "твой ответ будут читать вслух. Числа и сокращения пиши так, как их произносят. "
    "Если просьба неясна или распознана с ошибкой — коротко переспроси. "
    "Перед рискованным действием (удаление, отправка, покупка) сначала спроси подтверждение. "
    "Сделав дело, одной фразой скажи, что получилось, и можешь предложить следующий шаг. "
    "Не выдумывай: если чего-то не знаешь или не смог — так и скажи."
)

EXIT_WORDS = ("/exit", "/quit", "выход", "пока", "до свидания", "отбой")
CLEAR_WORDS = ("/clear", "забудь всё", "забудь все", "очисти историю", "начнём заново", "начнем заново")


COMMAND_FILE = r"E:\JARVIS\komanda.txt"
ANSWER_FILE = r"E:\JARVIS\otvet.txt"


def file_mode(brain):
    """Режим «почтовый ящик»: пишете команду в komanda.txt, сохраняете (Ctrl+S) —
    Джарвис выполняет её, говорит ответ вслух и дописывает его в otvet.txt."""
    import os
    import time
    from datetime import datetime

    if not os.path.exists(COMMAND_FILE):
        open(COMMAND_FILE, "w", encoding="utf-8").close()
    console.print(f"[bold green]Режим «почтовый ящик».[/bold green] Напишите команду в {COMMAND_FILE} и сохраните (Ctrl+S).")
    console.print(f"[dim]Ответы — вслух и в {ANSWER_FILE}. Выход — Ctrl+C или напишите в файле «выход».[/dim]")
    os.startfile(COMMAND_FILE)          # сразу открываем файл в Блокноте
    speak("Жду команду в файле.")

    last = os.path.getmtime(COMMAND_FILE)
    while True:
        time.sleep(1)
        try:
            mtime = os.path.getmtime(COMMAND_FILE)
        except OSError:
            continue
        if mtime == last:
            continue
        last = mtime
        time.sleep(0.3)                 # даём Блокноту дописать файл
        try:
            with open(COMMAND_FILE, encoding="utf-8-sig") as f:
                command = f.read().strip()
        except UnicodeDecodeError:      # файл сохранён не в UTF-8
            with open(COMMAND_FILE, encoding="cp1251") as f:
                command = f.read().strip()
        if not command:
            continue
        if command.lower().strip(" .!") in EXIT_WORDS:
            speak("До связи!")
            break
        console.print(f"\n[bold green]Команда из файла:[/bold green] {command}")
        try:
            answer = think_safe(brain, command)
        except Exception as e:
            answer = f"Ошибка: {e}"
            brain.history.clear()
        console.print(f"[bold cyan]JARVIS[/bold cyan] {answer}")
        with open(ANSWER_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%d.%m %H:%M}] КОМАНДА: {command}\nОТВЕТ: {answer}\n\n")
        speak(answer)
        console.print("[dim]Жду следующую команду в файле...[/dim]")


def think_safe(brain, user):
    """Ответ Claude. Если история разговора испортилась (ошибка 400 про tool_use /
    tool_result), очищает её и пробует ещё раз — вместо бесконечных ошибок."""
    try:
        return brain.think(user)
    except Exception as e:
        msg = str(e)
        if "tool_use" not in msg and "tool_result" not in msg and "400" not in msg:
            raise
        console.print("[dim]История разговора сбилась — очищаю и повторяю запрос.[/dim]")
        brain.history.clear()
        return brain.think(user)

TOOLS = [
    # Базовые
    {"name": "get_system_info", "description": "Информация о ПК", "input_schema": {"type": "object", "properties": {}, "required": []}},
    {"name": "open_website", "description": "Открыть сайт", "input_schema": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}},
    {"name": "analyze_screen", "description": "Посмотреть на экран", "input_schema": {"type": "object", "properties": {}, "required": []}},

    # Файлы
    {"name": "read_file", "description": "Прочитать файл", "input_schema": {"type": "object", "properties": {"filename": {"type": "string"}}, "required": ["filename"]}},
    {"name": "write_file", "description": "Создать файл", "input_schema": {"type": "object", "properties": {"filename": {"type": "string"}, "content": {"type": "string"}}, "required": ["filename", "content"]}},

    # Мышь и экран
    {"name": "get_screen_size", "description": "Разрешение экрана", "input_schema": {"type": "object", "properties": {}, "required": []}},
    {"name": "click_mouse", "description": "Клик мышью", "input_schema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}}, "required": ["x", "y"]}},
    {"name": "scroll_mouse", "description": "Прокрутка", "input_schema": {"type": "object", "properties": {"clicks": {"type": "integer"}}, "required": ["clicks"]}},

    # Система
    {"name": "run_command", "description": "Выполнить команду в PowerShell (например, 'start notepad' или 'ipconfig')", "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},

    # Окна
    {"name": "minimize_window", "description": "Свернуть окно (указать часть названия)", "input_schema": {"type": "object", "properties": {"title_part": {"type": "string"}}, "required": ["title_part"]}},
    {"name": "maximize_window", "description": "Развернуть окно", "input_schema": {"type": "object", "properties": {"title_part": {"type": "string"}}, "required": ["title_part"]}},
    {"name": "close_window", "description": "Закрыть окно", "input_schema": {"type": "object", "properties": {"title_part": {"type": "string"}}, "required": ["title_part"]}},

    # Озвучка в файл
    VOICEOVER_TOOL,

    # Клавиатура: печать текста и нажатие клавиш
    *KEYBOARD_TOOLS,
]

TOOL_FUNCTIONS = {
    "get_system_info": get_system_info,
    "open_website": open_website,
    "analyze_screen": analyze_screen,
    "read_file": read_file,
    "write_file": write_file,
    "get_screen_size": get_screen_size,
    "click_mouse": click_mouse,
    "scroll_mouse": scroll_mouse,
    "run_command": run_command,
    "minimize_window": minimize_window,
    "maximize_window": maximize_window,
    "close_window": close_window,
    "make_voiceover": make_voiceover,
    "type_text": type_text,
    "press_keys": press_keys,
}

def cli() -> None:
    try:
        llm = ClaudeProvider()
    except RuntimeError as e:
        console.print(f"[red]Ошибка:[/red] {e}")
        sys.exit(1)

    brain = Brain(llm=llm, system_prompt=SYSTEM_PROMPT + CHAT_STYLE, tools=TOOLS, tool_functions=TOOL_FUNCTIONS)

    console.print("[bold red]J.A.R.V.I.S. v1.3 - (ПОЛНЫЙ КОНТРОЛЬ)[/bold red]")
    console.print("[dim]Попробуйте: 'Запусти калькулятор' или 'Сверни все окна'[/dim]\n")

    # Режим выбирается один раз. В голосовом режиме — живой разговор:
    # вы говорите, он отвечает вслух и снова слушает. Выход — «пока» или «выход».
    # Любой ответ, кроме «т», включает голос. Если вместо ответа сразу написали
    # просьбу (например «привет джарвис») — она станет первым сообщением.
    if "--file" in sys.argv:
        mode = "ф"
    else:
        mode = Prompt.ask("[bold green]Нажмите Enter, чтобы говорить голосом (т — текстом, ф — команды из файла)[/bold green]", default="").strip()
    if mode.lower() in ("ф", "файл", "f", "file"):
        try:
            file_mode(brain)
        except KeyboardInterrupt:
            pass
        return
    voice_mode = mode.lower() not in ("т", "текст", "t", "text")
    first_message = mode if voice_mode and mode.lower() not in ("", "г", "g", "голос", "voice") else ""
    if voice_mode:
        console.print("[dim]Говорите. Чтобы закончить — скажите «пока». Ctrl+C — выход.[/dim]")
        speak("Слушаю вас.")

    while True:
        try:
            if first_message:
                user, first_message = first_message, ""
                console.print(f"[bold green]Вы:[/bold green] {user}")
            elif voice_mode:
                user = listen()
                if not user: continue
                console.print(f"[bold green]Вы:[/bold green] {user}")
            else:
                user = Prompt.ask("[bold green]Вы[/bold green]").strip()

            if not user: continue
            if user.lower().strip(" .!") in EXIT_WORDS:
                if voice_mode: speak("До связи!")
                break
            if user.lower().strip(" .!") in CLEAR_WORDS:
                brain.history.clear()
                if voice_mode: speak("Хорошо, начинаем с чистого листа.")
                console.print("[dim]История очищена.[/dim]")
                continue

            response_text = think_safe(brain, user)
            console.print(f"[bold cyan]JARVIS[/bold cyan] {response_text}\n")
            speak(response_text)

        except KeyboardInterrupt:
            break
        except Exception as e:
            console.print(f"[red]Ошибка: {e}[/red]")
            brain.history.clear()   # после сбоя история может быть битой — не тянем её дальше
            if voice_mode: speak("Что-то пошло не так. Попробуйте ещё раз.")

if __name__ == "__main__":
    cli()
