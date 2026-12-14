"""Бесплатная озвучка без API ключа: Edge TTS + gTTS fallback."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path


KYRGYZ_TEXT_VOICES = {
    "kyrgyz_gtts": "ky",  # gTTS напрямую поддерживает кыргызский
    "kazakh_edge": "kk-KZ-AigulNeural",  # ближайший тюркский
    "russian_edge": "ru-RU-SvetlanaNeural",  # хорошо читает кириллицу
    "russian_male": "ru-RU-DmitryNeural",
}

async def _edge_synthesize(text: str, out_path: Path, voice: str = "ru-RU-SvetlanaNeural") -> Path:
    import edge_tts
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(out_path))
    return out_path

def synthesize_free(
    text: str,
    out_path: Path,
    engine: str = "auto",  # auto | edge | gtts
    voice: str | None = None,
) -> Path:
    """
    Бесплатная озвучка без API ключа.
    engine=auto: пробует gTTS (ky) -> Edge TTS (ru-RU) -> Edge TTS (kk-KZ)
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not text.strip():
        raise ValueError("Пустой текст")

    # Разбиваем длинный текст
    chunks = _split_text(text, limit=4000)
    print(f"  Текст: {len(text)} символов, {len(chunks)} чанк(ов), движок: {engine}")

    if engine == "gtts" or (engine == "auto" and _has_gtts()):
        try:
            return _synthesize_gtts_chunks(chunks, out_path, lang="ky")
        except Exception as e:
            print(f"  gTTS не сработал ({e}), пробую Edge TTS...")
            engine = "edge"

    if engine in ("edge", "auto"):
        v = voice or "ru-RU-SvetlanaNeural"
        print(f"  Edge TTS голос: {v}")
        if len(chunks) == 1:
            asyncio.run(_edge_synthesize(chunks[0], out_path, v))
        else:
            # Склеиваем чанки
            import tempfile
            from .ffmpeg_utils import run as ffmpeg_run
            with tempfile.TemporaryDirectory() as tmp_s:
                tmp = Path(tmp_s)
                parts = []
                for i, chunk in enumerate(chunks):
                    part = tmp / f"part_{i:03}.mp3"
                    print(f"    [{i+1}/{len(chunks)}] {len(chunk)} симв...")
                    asyncio.run(_edge_synthesize(chunk, part, v))
                    parts.append(part)
                concat = tmp / "concat.txt"
                concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
                ffmpeg_run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(out_path)])
        print(f"✓ Сохранено: {out_path} ({out_path.stat().st_size/1024:.0f} KB)")
        return out_path

    raise RuntimeError("Не удалось синтезировать ни одним движком")


def _has_gtts() -> bool:
    try:
        import gtts
        return True
    except ImportError:
        return False

def _synthesize_gtts_chunks(chunks: list[str], out_path: Path, lang: str = "ky") -> Path:
    from gtts import gTTS
    import tempfile
    from .ffmpeg_utils import run as ffmpeg_run

    with tempfile.TemporaryDirectory() as tmp_s:
        tmp = Path(tmp_s)
        parts = []
        for i, chunk in enumerate(chunks):
            part = tmp / f"part_{i:03}.mp3"
            print(f"    gTTS [{i+1}/{len(chunks)}] lang={lang}...")
            tts = gTTS(text=chunk, lang=lang, slow=False)
            tts.save(str(part))
            parts.append(part)

        if len(parts) == 1:
            parts[0].rename(out_path)
        else:
            concat = tmp / "concat.txt"
            concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
            ffmpeg_run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(out_path)])

    print(f"✓ gTTS сохранено: {out_path} ({out_path.stat().st_size/1024:.0f} KB)")
    return out_path


def _split_text(text: str, limit: int = 4000) -> list[str]:
    import re
    sentences = re.split(r"(?<=[.!?।۔؟»])\s+", text.strip())
    chunks: list[str] = []
    cur = ""
    for s in sentences:
        if len(cur) + len(s) + 1 <= limit:
            cur = f"{cur} {s}".strip() if cur else s
        else:
            if cur:
                chunks.append(cur)
            if len(s) > limit:
                words = s.split()
                buf = ""
                for w in words:
                    if len(buf) + len(w) + 1 <= limit:
                        buf = f"{buf} {w}".strip() if buf else w
                    else:
                        chunks.append(buf)
                        buf = w
                cur = buf
            else:
                cur = s
    if cur:
        chunks.append(cur)
    return chunks
