"""Озвучка текста через ElevenLabs API."""

from __future__ import annotations

import os
import sys
import time
import json
import urllib.request
import urllib.error
from pathlib import Path

# Популярные голоса ElevenLabs (можно переопределить через voice_id)
DEFAULT_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"  # Rachel - универсальный, хорошо для кыргызского с multilingual_v2
DEFAULT_MODEL = "eleven_multilingual_v2"  # поддерживает кыргызский, русский, турецкий и др.

API_BASE = "https://api.elevenlabs.io/v1"


def _get_api_key(explicit: str | None = None) -> str:
    key = explicit or os.environ.get("ELEVENLABS_API_KEY") or os.environ.get("ELEVEN_API_KEY")
    if not key:
        raise ValueError(
            "Не найден ELEVENLABS_API_KEY. Установите переменную окружения:\n"
            "  export ELEVENLABS_API_KEY='sk-...'\n"
            "или передайте --api-key"
        )
    return key


def list_voices(api_key: str | None = None) -> list[dict]:
    """Список доступных голосов."""
    key = _get_api_key(api_key)
    req = urllib.request.Request(
        f"{API_BASE}/voices",
        headers={"xi-api-key": key},
    )
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode())
        return data.get("voices", [])


def synthesize(
    text: str,
    out_path: Path,
    voice_id: str = DEFAULT_VOICE_ID,
    model_id: str = DEFAULT_MODEL,
    api_key: str | None = None,
    stability: float = 0.5,
    similarity_boost: float = 0.75,
    style: float = 0.0,
    speed: float = 1.0,
) -> Path:
    """
    Озвучивает текст и сохраняет mp3.
    Поддерживает длинные тексты — автоматически разбивает на чанки по ~2500 символов.
    """
    if not text.strip():
        raise ValueError("Пустой текст для озвучки")

    key = _get_api_key(api_key)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Разбиваем длинный текст на части (лимит ElevenLabs ~ 5000 символов, берём с запасом)
    chunks = _split_text(text, limit=2500)

    if len(chunks) == 1:
        _synthesize_chunk(chunks[0], out_path, voice_id, model_id, key, stability, similarity_boost, style, speed)
    else:
        # Синтезируем каждый чанк отдельно, затем склеиваем через ffmpeg
        import tempfile
        from .ffmpeg_utils import run as ffmpeg_run, require_ffmpeg

        require_ffmpeg()
        with tempfile.TemporaryDirectory() as tmp_s:
            tmp = Path(tmp_s)
            parts = []
            for i, chunk in enumerate(chunks):
                part = tmp / f"part_{i:03}.mp3"
                print(f"  [TTS {i+1}/{len(chunks)}] {len(chunk)} символов...")
                _synthesize_chunk(chunk, part, voice_id, model_id, key, stability, similarity_boost, style, speed)
                parts.append(part)
                time.sleep(0.3)  # чтобы не упереться в rate limit

            # Склейка через ffmpeg concat
            concat = tmp / "concat.txt"
            concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
            ffmpeg_run([
                "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                "-i", str(concat), "-c", "copy", str(out_path)
            ])

    print(f"✓ Озвучка сохранена: {out_path} ({out_path.stat().st_size / 1024:.0f} KB)")
    return out_path


def _synthesize_chunk(
    text: str, out_path: Path, voice_id: str, model_id: str, api_key: str,
    stability: float, similarity_boost: float, style: float, speed: float,
) -> None:
    url = f"{API_BASE}/text-to-speech/{voice_id}"
    payload = json.dumps({
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity_boost,
            "style": style,
            "use_speaker_boost": True,
            "speed": speed,
        },
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            out_path.write_bytes(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="ignore")
        raise RuntimeError(f"ElevenLabs API ошибка {e.code}: {body}") from e


def _split_text(text: str, limit: int = 2500) -> list[str]:
    """Делит текст по предложениям, чтобы не резать на полуслове."""
    import re
    # Разделяем по абзацам и предложениям
    sentences = re.split(r"(?<=[.!?।۔؟»])\s+", text.strip())
    chunks: list[str] = []
    current = ""
    for sent in sentences:
        if len(current) + len(sent) + 1 <= limit:
            current = f"{current} {sent}".strip() if current else sent
        else:
            if current:
                chunks.append(current)
            # Если одно предложение длиннее лимита — режем по словам
            if len(sent) > limit:
                words = sent.split()
                buf = ""
                for w in words:
                    if len(buf) + len(w) + 1 <= limit:
                        buf = f"{buf} {w}".strip() if buf else w
                    else:
                        chunks.append(buf)
                        buf = w
                current = buf
            else:
                current = sent
    if current:
        chunks.append(current)
    return chunks
