import asyncio
import os
import re
import subprocess
import tempfile
import threading

# Озвучка Джарвиса.
# Порядок: выбранный голос (ENGINE) -> второй бесплатный онлайн-голос -> голос Windows.
#   edge   — нейронные голоса Microsoft (Светлана / Дмитрий), звучат живее всего
#   google — Google TTS, один женский голос, просто и надёжно
# Обоим нужен интернет. Без интернета говорит встроенный голос Windows.

ENGINE = "edge"                  # "edge" или "google"
VOICE = "ru-RU-SvetlanaNeural"   # голос edge. Мужской: "ru-RU-DmitryNeural"
RATE = "+10%"                    # скорость edge: "-20%" медленнее, "+25%" быстрее
PITCH = "+0Hz"                   # высота edge: "-10Hz" ниже, "+10Hz" выше
GOOGLE_LANG = "ru"               # язык Google TTS
FALLBACK_RATE = 1                # скорость голоса Windows: от -10 до 10
MAX_CHARS = 700                  # длинные ответы в разговоре обрезаются

EDGE_VOICES = {
    "женский": "ru-RU-SvetlanaNeural", "светлана": "ru-RU-SvetlanaNeural",
    "мужской": "ru-RU-DmitryNeural", "дмитрий": "ru-RU-DmitryNeural",
}

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    from gtts import gTTS
except ImportError:
    gTTS = None

# Встроенный голос Windows (запасной вариант)
_PS_SAPI = (
    "Add-Type -AssemblyName System.Speech;"
    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
    "$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and "
    "$_.VoiceInfo.Culture.Name -like 'ru*' } | Select-Object -First 1;"
    "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) };"
    "$s.Rate = [int]$env:JARVIS_RATE;"
    "$s.Speak($env:JARVIS_SAY)"
)

# Проигрывание mp3 через Windows Media Player, без лишних программ.
# Ждём, пока звук закончится (не дольше 3 минут).
_PS_PLAY = (
    "$w = New-Object -ComObject WMPlayer.OCX;"
    "$w.settings.volume = 100;"
    "$w.URL = $env:JARVIS_MP3;"
    "$w.controls.play();"
    "$t = 0; $started = $false;"
    "while ($t -lt 1800) {"
    "  Start-Sleep -Milliseconds 100; $t++;"
    "  $st = $w.playState;"
    "  if ($st -eq 3) { $started = $true }"
    "  if ($started -and ($st -eq 1 -or $st -eq 8)) { break }"
    "  if (-not $started -and $t -gt 100) { exit 2 }"
    "};"
    "$w.close()"
)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_lock = threading.Lock()


def clean_text(text: str, limit: int | None = MAX_CHARS) -> str:
    """Убирает разметку, ссылки и код, чтобы их не читали вслух."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"https?://\S+", " ссылка ", text)
    text = re.sub(r"[\[\]\*#`_>|~\"]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        cut = text[:limit]
        end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        text = cut[: end + 1] if end > limit // 2 else cut
    return text


def save_audio(text: str, path: str, engine: str = ENGINE, voice: str = "") -> str:
    """Сохраняет озвучку в mp3. Пробует выбранный движок, потом второй.
    Возвращает название сработавшего движка, при неудаче бросает ошибку."""
    order = [engine, "google" if engine == "edge" else "edge"]
    errors = []
    for eng in order:
        try:
            if eng == "edge":
                if edge_tts is None:
                    raise RuntimeError("edge-tts не установлен")
                name = EDGE_VOICES.get((voice or "").strip().lower(), voice or VOICE)
                asyncio.run(edge_tts.Communicate(text, name, rate=RATE, pitch=PITCH).save(path))
            else:
                if gTTS is None:
                    raise RuntimeError("gTTS не установлен")
                gTTS(text, lang=GOOGLE_LANG).save(path)
            if os.path.exists(path) and os.path.getsize(path) > 0:
                return eng
            raise RuntimeError("пустой файл")
        except Exception as e:
            errors.append(f"{eng}: {e}")
    raise RuntimeError("; ".join(errors))


def _powershell(script: str, **env_vars) -> int:
    env = dict(os.environ, **env_vars)
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        env=env, capture_output=True, creationflags=_NO_WINDOW,
    )
    return result.returncode


def _speak_online(text: str) -> bool:
    """Красивый голос. True — получилось, False — нужен голос Windows."""
    fd, path = tempfile.mkstemp(suffix=".mp3", prefix="jarvis_")
    os.close(fd)
    try:
        engine = save_audio(text, path)
        code = _powershell(_PS_PLAY, JARVIS_MP3=path)
        if code != 0:
            print(f"[Голос {engine} готов, но Windows Media Player не проиграл его (код {code}). "
                  f"Говорю голосом Windows]")
        return code == 0
    except Exception as e:
        print(f"[Онлайн-голос недоступен ({e}), говорю голосом Windows]")
        return False
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _speak_windows(text: str) -> None:
    code = _powershell(_PS_SAPI, JARVIS_SAY=text, JARVIS_RATE=str(FALLBACK_RATE))
    if code != 0:
        print(f"[Голос Windows тоже не сработал (код {code})]")


def _run(text: str) -> None:
    try:
        with _lock:  # фразы не накладываются друг на друга
            if not _speak_online(text):
                _speak_windows(text)
    except Exception as e:
        print(f"[Ошибка голоса]: {e}")


def speak(text: str, wait: bool = True) -> None:
    """Озвучивает текст. wait=False — говорит в фоне, не останавливая работу."""
    clean = clean_text(text or "")
    if not clean:
        return
    if wait:
        _run(clean)
    else:
        threading.Thread(target=_run, args=(clean,), daemon=True).start()


if __name__ == "__main__":
    # Проверка голоса: python -m tools.voice
    speak("Здравствуйте! Я Джарвис. Теперь у меня новый голос. Как вам?")
