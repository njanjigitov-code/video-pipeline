import time
import base64
import ctypes
from datetime import datetime
from pathlib import Path

from main import TOOLS, TOOL_FUNCTIONS, SYSTEM_PROMPT
from llm.providers.claude import ClaudeProvider
from tools.voice import speak
from tools.ears import listen

MAX_STEPS = 400
MAX_HOURS = 8
KEEP_FULL = 4
VOICE_REPORT = True   # озвучивать начало работы и итоговый отчёт (False — молча)

START_WORDS = ("старт", "start")
YES_WORDS = ("да", "начинай", "давай", "старт", "поехали")
NO_WORDS = ("нет", "заново", "неправильно")

BASE = Path(r"E:\JARVIS")
TASK_FILE = BASE / "task.txt"
LOG_FILE = BASE / "log.txt"
REPORT_FILE = BASE / "report.txt"

AUTO_PROMPT = SYSTEM_PROMPT + (
    " Сейчас ты работаешь в режиме АВТОПИЛОТ: пользователь спит и не может отвечать. "
    "Не задавай вопросов — сам принимай разумные решения и доводи задачу до конца. "
    "Работай пошагово через инструменты. Не трогай файлы, не относящиеся к задаче. "
    "Работа с экраном: перед каждым кликом смотри на экран через analyze_screen, "
    "после клика проверяй результат. Координаты для click_mouse бери по сетке последнего скриншота; "
    "красный кружок показывает, куда попал прошлый клик — если мимо, поправь координаты. "
    "Если одно и то же не получается 3 раза — попробуй другой способ (клавиатура, tab, другой элемент). Чтобы ввести текст — кликни в поле и вызови type_text; "
    "клавиши и сочетания (enter, tab, ctrl+a) — press_keys. Длинный текст из файла: "
    "run_command \"Get-Content 'путь' -Raw -Encoding UTF8 | Set-Clipboard\", "
    "кликни в поле и press_keys 'ctrl+v'. В окне выбора файла напечатай полный путь и нажми enter. "
    "Чтобы подождать, используй run_command \"Start-Sleep 55\". "
    "Когда задача полностью выполнена, напиши слово ГОТОВО и краткий отчёт: "
    "что сделано, где лежат результаты, что не получилось."
)


def log(text):
    line = f"[{datetime.now():%H:%M:%S}] {text}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def keep_awake(on):
    flags = 0x80000000 | (0x00000003 if on else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flags)


def shrink_old(messages):
    for msg in messages[:-KEEP_FULL]:
        if msg["role"] == "user" and isinstance(msg["content"], list):
            for block in msg["content"]:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    block["content"] = "[старый результат скрыт]"


def call_llm(llm, messages):
    for attempt in range(6):
        try:
            return llm.chat(messages, system=AUTO_PROMPT, tools=TOOLS)
        except Exception as e:
            wait = 30 * (attempt + 1)
            log(f"Ошибка API: {e}. Повтор через {wait} сек.")
            time.sleep(wait)
    raise RuntimeError("API не отвечает, автопилот остановлен.")


def image_result(tool_id, result):
    path = result.replace("IMG:", "").strip()
    try:
        with open(path, "rb") as f:
            data = base64.b64encode(f.read()).decode("utf-8")
        return {"type": "tool_result", "tool_use_id": tool_id, "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}}
        ]}
    except Exception as e:
        return {"type": "tool_result", "tool_use_id": tool_id, "content": f"Ошибка картинки: {e}"}


def run_tool(block):
    func = TOOL_FUNCTIONS.get(block.name)
    try:
        result = func(**block.input) if func else f"Нет инструмента {block.name}"
    except Exception as e:
        result = f"Ошибка: {e}"
    result = str(result)
    log(f"  {block.name}({block.input}) -> {result[:200]}")
    if result.startswith("IMG:"):
        return image_result(block.id, result)
    return {"type": "tool_result", "tool_use_id": block.id, "content": result[:3000]}


def say(text, wait=False):
    if VOICE_REPORT:
        speak(text, wait=wait)


def read_task_text():
    print("Вставьте или напишите задание. В конце отдельной строкой напишите СТАРТ")
    print("(если сразу написать СТАРТ — возьмётся задание из task.txt)")
    lines = []
    while True:
        line = input()
        if line.strip().upper() in ("СТАРТ", "START"):
            break
        lines.append(line)
    return "\n".join(lines).strip()


def confirm_voice(task):
    """Зачитывает понятое задание и ждёт «да» или «нет». None — продиктовать заново."""
    speak("Я понял так: " + task + ". Начинать? Скажите да или нет.")
    for _ in range(2):
        words = listen(timeout=12).lower().split()
        print(f"  Ответ: {' '.join(words) or '(тишина)'}")
        if any(w in YES_WORDS for w in words):
            return True
        if any(w in NO_WORDS for w in words):
            return None
        speak("Не расслышал. Скажите да или нет.")
    # голос не разобрал — спрашиваем с клавиатуры
    answer = input("Начинать? (д — да, н — продиктовать заново, о — отмена): ").strip().lower()
    if answer in ("д", "да", "y", "yes"):
        return True
    if answer in ("о", "отмена"):
        return False
    return None


def read_task_voice():
    """Задание голосом. Фразы копятся, пока вы не скажете «старт».
    «сброс» — начать заново, «отмена» — выйти."""
    while True:
        print("Говорите задание. В конце скажите СТАРТ. «Сброс» — начать заново, «отмена» — выход.")
        speak("Слушаю. Говорите задание. В конце скажите: старт.")
        parts = []
        while True:
            phrase = listen()
            if not phrase:
                continue
            print(f"  Услышал: {phrase}")
            words = phrase.lower().split()
            if phrase.lower() in ("отмена", "выход"):
                return None
            if phrase.lower() in ("сброс", "заново"):
                parts = []
                speak("Хорошо, начинаем заново.")
                continue
            if words[-1] in START_WORDS:
                parts.append(" ".join(phrase.split()[:-1]))
                break
            parts.append(phrase)

        task = " ".join(p for p in parts if p).strip()
        if not task:
            speak("Задание пустое. Возьму его из файла task.txt.")
            return ""
        print(f"\nЗадание: {task}\n")
        ok = confirm_voice(task)
        if ok is True:
            return task
        if ok is False:
            return None
        # ok is None — диктуем заново


def read_task():
    mode = input("Как дать задание? Enter — текстом, г — голосом: ").strip().lower()
    if mode in ("г", "голос", "v", "voice"):
        return read_task_voice()
    return read_task_text()


def main():
    task = read_task()
    if task is None:
        print("Отменено.")
        return
    task = task or TASK_FILE.read_text(encoding="utf-8").strip()
    if not task:
        print("Файл task.txt пустой — напишите в нём задание.")
        return

    llm = ClaudeProvider()
    messages = [{"role": "user", "content": "ЗАДАНИЕ:\n" + task}]
    start = time.time()
    final_text = "Автопилот остановлен по лимиту, задача могла остаться недоделанной."

    log("=" * 50)
    log("АВТОПИЛОТ ЗАПУЩЕН. Задание: " + task[:300])
    keep_awake(True)
    say("Принял задание. Начинаю работу.")

    try:
        for step in range(1, MAX_STEPS + 1):
            if time.time() - start > MAX_HOURS * 3600:
                log("Достигнут лимит времени.")
                break

            response = call_llm(llm, messages)
            clean = [b for b in response.raw_content if b.type not in ("thinking", "redacted_thinking")]
            messages.append({"role": "assistant", "content": clean or [{"type": "text", "text": "..."}]})
            log(f"Шаг {step}")

            if response.stop_reason == "tool_use":
                results = [run_tool(b) for b in response.raw_content if b.type == "tool_use"]
                messages.append({"role": "user", "content": results})
            else:
                text = response.text or ""
                log("JARVIS: " + text[:500])
                if "ГОТОВО" in text.upper() and "НЕ ГОТОВО" not in text.upper():
                    final_text = text
                    break
                messages.append({"role": "user", "content":
                    "Продолжай работу над заданием. Если всё сделано — напиши ГОТОВО и отчёт."})

            shrink_old(messages)
    except Exception as e:
        final_text = f"Автопилот остановлен из-за ошибки: {e}"
        log(final_text)
    finally:
        keep_awake(False)

    REPORT_FILE.write_text(final_text, encoding="utf-8")
    log("АВТОПИЛОТ ЗАВЕРШЁН. Отчёт: " + str(REPORT_FILE))
    say("Работа завершена. " + final_text.replace("ГОТОВО", "").strip(), wait=True)


if __name__ == "__main__":
    main()
