import json
import queue
import sys
import time

import sounddevice as sd
import vosk

# Распознавание речи без интернета (Vosk). Модель лежит в E:\JARVIS\
MODEL_PATH = r"E:\JARVIS\vosk-model-small-ru-0.22"

vosk.SetLogLevel(-1)  # убрать служебный мусор Vosk из окна

q = queue.Queue()
_model = None


def _get_model():
    # Модель загружается один раз, а не при каждой фразе
    global _model
    if _model is None:
        _model = vosk.Model(MODEL_PATH)
    return _model


def _callback(indata, frames, time_info, status):
    if status:
        print(status, file=sys.stderr)
    q.put(bytes(indata))


def listen(timeout: float | None = None) -> str:
    """Слушает микрофон и возвращает одну распознанную фразу.

    timeout — сколько секунд ждать (None — ждать сколько угодно).
    При ошибке пишет её в окно и возвращает пустую строку.
    """
    try:
        model = _get_model()
    except Exception as e:
        print(f"[Ошибка загрузки модели Vosk: {e}. Проверьте путь: {MODEL_PATH}]")
        return ""

    try:
        samplerate = int(sd.query_devices(None, "input")["default_samplerate"])
    except Exception as e:
        print(f"[Микрофон не найден: {e}]")
        return ""

    rec = vosk.KaldiRecognizer(model, samplerate)

    # выбрасываем старый звук, оставшийся с прошлого раза
    while not q.empty():
        q.get_nowait()

    print("\n[Слушаю... Говорите]")
    start = time.time()
    try:
        with sd.RawInputStream(samplerate=samplerate, blocksize=8000, device=None,
                               dtype="int16", channels=1, callback=_callback):
            while True:
                try:
                    data = q.get(timeout=0.5)
                except queue.Empty:
                    data = None
                if data and rec.AcceptWaveform(data):
                    text = json.loads(rec.Result()).get("text", "").strip()
                    if text:
                        return text
                if timeout and time.time() - start > timeout:
                    return json.loads(rec.FinalResult()).get("text", "").strip()
    except KeyboardInterrupt:
        return ""
    except Exception as e:
        print(f"[Ошибка микрофона: {e}]")
        return ""
