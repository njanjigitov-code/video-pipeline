import json
import math
import queue
import sys
import time
from array import array

import sounddevice as sd

# Слух Джарвиса.
# 1) Записываем фразу: где вы начали и закончили говорить, определяет Vosk (не путает речь с шумом).
# 2) Распознаём бесплатным Google — точно, но нужен интернет.
# 3) Нет интернета — распознаём офлайн моделью Vosk (хуже, но без интернета).

LANGUAGE = "ru-RU"
MODEL_PATH = r"E:\JARVIS\vosk-model-small-ru-0.22"
SAMPLE_RATE = 16000
MIC_DEVICE = None          # номер микрофона из proverka_mikrofona.bat (None — микрофон Windows по умолчанию)
LISTEN_MODE = "google"     # "google" — слушает сам, речь находит Google (лучше всего для шумного микрофона)
                          # "push"   — нажал Enter, говоришь, снова Enter
                          # "vosk"   — слушает сам, речь находит Vosk (для чистого микрофона)
WINDOW = 3.0              # режим google: длина куска, который проверяется на речь, секунд
TAIL = 1.5                # режим google: кусок тишины, после которого фраза считается законченной
PUSH_TO_TALK = LISTEN_MODE == "push"
BLOCK = 1600              # 0,1 секунды звука
SILENCE_END = 1.0         # сколько секунд тишины = конец фразы
MAX_PHRASE = 20           # максимальная длина фразы, секунд
MIN_LEVEL = 120           # минимальная громкость речи (чем меньше, тем чувствительнее)
SENSITIVITY = 1.5         # во сколько раз речь громче фона (меньше — чувствительнее)
SHOW_LEVEL = True         # показывать громкость микрофона (False — скрыть)

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    import vosk
    vosk.SetLogLevel(-1)
except ImportError:
    vosk = None

q = queue.Queue()
_vosk_model = None
_mic_shown = False


def _callback(indata, frames, time_info, status):
    q.put(bytes(indata))


def _level(chunk: bytes) -> float:
    samples = array("h", chunk)
    if not samples:
        return 0.0
    mean = sum(samples) / len(samples)          # убираем постоянный сдвиг (гул/смещение)
    return math.sqrt(sum((s - mean) ** 2 for s in samples) / len(samples))


def _record_energy(timeout):
    """Запасной способ: фраза по громкости. Возвращает байты звука (16 кГц, 16 бит) или b''."""
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK, dtype="int16",
                           channels=1, callback=_callback, device=MIC_DEVICE):
        # полсекунды слушаем фоновый шум, чтобы понять, что считать тишиной
        levels = sorted(_level(q.get()) for _ in range(5))
        noise = levels[len(levels) // 2]        # медиана: случайный стук не завышает порог
        threshold = max(MIN_LEVEL, noise * SENSITIVITY)

        print("\n[Слушаю... Говорите]")
        start = time.time()
        speech, pre, silent, talking = [], [], 0.0, False
        while True:
            chunk = q.get()
            lvl = _level(chunk)
            if SHOW_LEVEL:
                bar = "#" * min(40, int(lvl / max(threshold, 1) * 10))
                print(f"  громкость {int(lvl):5d} (порог {int(threshold)}) {bar:<40}", end="\r")
            if not talking:
                pre = (pre + [chunk])[-3:]          # не теряем начало первого слова
                if lvl <= threshold:                # фон медленно подстраивается под шум
                    noise = noise * 0.95 + lvl * 0.05
                    threshold = max(MIN_LEVEL, noise * SENSITIVITY)
                if lvl > threshold:
                    talking, speech = True, list(pre)
                elif timeout and time.time() - start > timeout:
                    return b""
                continue
            speech.append(chunk)
            silent = silent + 0.1 if lvl <= threshold else 0.0
            if silent >= SILENCE_END or len(speech) * 0.1 >= MAX_PHRASE:
                if SHOW_LEVEL:
                    print(" " * 75, end="\r")
                print("[Распознаю...]")
                return b"".join(speech)


def _get_vosk():
    global _vosk_model
    if vosk is None:
        raise RuntimeError("Vosk не установлен")
    if _vosk_model is None:
        _vosk_model = vosk.Model(MODEL_PATH)
    return _vosk_model


def _record_vosk(timeout):
    """Начало и конец фразы определяет Vosk — он отличает речь от шума,
    а не просто громкость. Возвращает (звук, текст Vosk)."""
    rec = vosk.KaldiRecognizer(_get_vosk(), SAMPLE_RATE)
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK, dtype="int16",
                           channels=1, callback=_callback, device=MIC_DEVICE):
        print("\n[Слушаю... Говорите]")
        start = time.time()
        pre, audio, talking = [], [], False
        while True:
            chunk = q.get()
            if SHOW_LEVEL:
                state = "РЕЧЬ" if talking else "тишина"
                print(f"  громкость {int(_level(chunk)):5d}  [{state}]   ", end="\r")
            done = rec.AcceptWaveform(chunk)
            if talking:
                audio.append(chunk)
                if done or len(audio) * 0.1 >= MAX_PHRASE:
                    text = json.loads(rec.Result() if done else rec.FinalResult()).get("text", "").strip()
                    if SHOW_LEVEL:
                        print(" " * 60, end="\r")
                    print("[Распознаю...]")
                    return b"".join(audio), text
                continue
            pre = (pre + [chunk])[-8:]            # не теряем начало первого слова
            if done:
                json.loads(rec.Result())           # был только шум — сбрасываем
            elif json.loads(rec.PartialResult()).get("partial", "").strip():
                talking, audio = True, list(pre)
            if timeout and not talking and time.time() - start > timeout:
                return b"", ""


def _record_push(timeout):
    """Режим «нажал и говори»: запись от Enter до Enter. Не зависит от шума."""
    import threading
    input("\n[Нажмите Enter и говорите. Закончили — снова Enter]")
    stop = threading.Event()
    threading.Thread(target=lambda: (input(), stop.set()), daemon=True).start()
    audio = []
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK, dtype="int16",
                           channels=1, callback=_callback, device=MIC_DEVICE):
        print("[Запись... говорите, в конце нажмите Enter]")
        start = time.time()
        while not stop.is_set() and time.time() - start < MAX_PHRASE:
            try:
                audio.append(q.get(timeout=0.1))
            except queue.Empty:
                pass
    if not stop.is_set():
        print(f"[Прошло {MAX_PHRASE} секунд, запись остановлена. Нажмите Enter]")
        stop.wait()
    print("[Распознаю...]")
    return b"".join(audio), ""


def _collect(seconds: float) -> bytes:
    need = int(seconds * SAMPLE_RATE) * 2
    chunks, got = [], 0
    while got < need:
        c = q.get()
        chunks.append(c)
        got += len(c)
    return b"".join(chunks)


def _listen_google_auto(timeout):
    """Слушает сам: каждые WINDOW секунд проверяет у Google, есть ли речь.
    Нашёл слова — дослушивает до паузы и распознаёт фразу целиком."""
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK, dtype="int16",
                           channels=1, callback=_callback, device=MIC_DEVICE):
        print("\n[Слушаю... Говорите]")
        start, prev = time.time(), b""
        while True:
            if timeout and time.time() - start > timeout:
                return ""
            window = _collect(WINDOW)
            clip = prev + window
            first = _google(clip)
            if not first:
                prev = window[-int(0.8 * SAMPLE_RATE) * 2:]   # хвост — чтобы не обрезать начало слова
                continue
            print("[Слышу вас...]")
            audio = clip
            while len(audio) / (SAMPLE_RATE * 2) < MAX_PHRASE:
                tail = _collect(TAIL)
                audio += tail
                if not _google(tail):
                    break
            print("[Распознаю...]")
            return _google(audio) or first


def _record(timeout):
    """Записывает одну фразу. Возвращает (звук, текст Vosk или '')."""
    while not q.empty():
        q.get_nowait()
    global _mic_shown
    if not _mic_shown:
        _mic_shown = True
        try:
            info = sd.query_devices(MIC_DEVICE, "input")
            print(f"[Микрофон: {info['name']}]")
        except Exception:
            pass
    if PUSH_TO_TALK:
        return _record_push(timeout)
    try:
        return _record_vosk(timeout)
    except Exception as e:
        print(f"[Vosk недоступен ({str(e)[:60]}), слушаю по громкости]")
        return _record_energy(timeout), ""


def _google(audio: bytes) -> str:
    if sr is None:
        raise RuntimeError("SpeechRecognition не установлен")
    data = sr.AudioData(audio, SAMPLE_RATE, 2)
    try:
        return sr.Recognizer().recognize_google(data, language=LANGUAGE).strip()
    except sr.UnknownValueError:
        return ""                                  # Google не разобрал слов — это не ошибка


def _vosk(audio: bytes) -> str:
    rec = vosk.KaldiRecognizer(_get_vosk(), SAMPLE_RATE)
    rec.AcceptWaveform(audio)
    return json.loads(rec.FinalResult()).get("text", "").strip()


def listen(timeout: float | None = None) -> str:
    """Слушает микрофон и возвращает одну распознанную фразу ('' — ничего не услышал).

    timeout — сколько секунд ждать начала речи (None — ждать сколько угодно).
    """
    if LISTEN_MODE == "google":
        global _mic_shown
        while not q.empty():
            q.get_nowait()
        if not _mic_shown:
            _mic_shown = True
            try:
                print(f"[Микрофон: {sd.query_devices(MIC_DEVICE, 'input')['name']}]")
            except Exception:
                pass
        try:
            return _listen_google_auto(timeout)
        except KeyboardInterrupt:
            return ""
        except Exception as e:
            print(f"[Google недоступен ({str(e)[:60]}). Пока без интернета: Enter — говорить]")
            # без интернета — режим «нажал и говори» + офлайн Vosk
            try:
                audio, _ = _record_push(timeout)
                return _vosk(audio) if audio else ""
            except Exception as e2:
                print(f"[Ошибка: {e2}]")
                return ""

    try:
        audio, vosk_text = _record(timeout)
    except KeyboardInterrupt:
        return ""
    except Exception as e:
        print(f"[Ошибка микрофона: {e}]")
        time.sleep(1)
        return ""
    if not audio:
        return ""

    try:
        text = _google(audio)
        if not text:
            print("[Не разобрал слов, повторите]")
        return text
    except Exception as e:
        print(f"[Google недоступен ({str(e)[:60]}), распознаю офлайн]")
    if vosk_text:
        return vosk_text
    try:
        return _vosk(audio)
    except Exception as e:
        print(f"[Ошибка распознавания: {e}]")
        return ""
