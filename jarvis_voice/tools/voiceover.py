import re
from datetime import datetime
from pathlib import Path

from tools.voice import clean_text, save_audio

# Готовые озвучки (mp3 + текст рядом) складываются сюда
OUT_DIR = Path(r"E:\JARVIS\workspace\ozvuchka")


def make_voiceover(text: str, filename: str = "", engine: str = "edge", voice: str = "женский") -> str:
    """Записывает озвучку текста в mp3 и сохраняет рядом сам текст (.txt)."""
    text = clean_text(text or "", limit=None)
    if not text:
        return "Ошибка: пустой текст для озвучки."

    name = re.sub(r'[\\/:*?"<>|]+', "_", (filename or "").strip()) or f"ozvuchka_{datetime.now():%Y%m%d_%H%M%S}"
    name = name.removesuffix(".mp3")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mp3 = OUT_DIR / f"{name}.mp3"
    txt = OUT_DIR / f"{name}.txt"

    engine = "google" if (engine or "").lower().startswith(("g", "г")) else "edge"
    try:
        used = save_audio(text, str(mp3), engine=engine, voice=voice)
    except Exception as e:
        mp3.unlink(missing_ok=True)
        return f"Не удалось сделать озвучку: {e}"

    txt.write_text(text, encoding="utf-8")
    note = "" if used == engine else f" (выбранный голос не сработал, использован {used})"
    return f"Озвучка готова: {mp3}. Текст: {txt}. Голос: {used}{note}."


TOOL = {
    "name": "make_voiceover",
    "description": (
        "Записать озвучку текста в mp3-файл (для видео, Shorts, рилсов). "
        "Если пользователь просит написать текст и озвучить — сначала сам напиши текст, "
        "покажи его в ответе, затем вызови этот инструмент. Файлы сохраняются в "
        "E:\\JARVIS\\workspace\\ozvuchka (mp3 и txt рядом). "
        "engine: 'edge' (голоса Microsoft, звучат живее) или 'google' (Google TTS). "
        "voice (только для edge): 'женский' (Светлана) или 'мужской' (Дмитрий). "
        "Русский язык; примерно 2,5 слова = 1 секунда речи."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "Текст, который нужно озвучить"},
            "filename": {"type": "string", "description": "Имя файла без расширения, латиницей"},
            "engine": {"type": "string", "enum": ["edge", "google"]},
            "voice": {"type": "string", "enum": ["женский", "мужской"]},
        },
        "required": ["text"],
    },
}
