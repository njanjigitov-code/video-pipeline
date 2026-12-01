"""Генерация субтитров .srt из текста сценария."""

from __future__ import annotations

import re
from pathlib import Path


def _fmt(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def chunk_words(text: str, words_per_line: int = 4) -> list[str]:
    words = re.findall(r"\S+", text)
    return [" ".join(words[i:i + words_per_line]) for i in range(0, len(words), words_per_line)]


def build_srt(text: str, duration: float, out_path: Path, words_per_line: int = 4) -> Path:
    """Распределяет фразы по длительности озвучки пропорционально числу символов."""
    chunks = chunk_words(text, words_per_line)
    if not chunks:
        raise ValueError("Пустой текст для субтитров")
    weights = [max(len(c), 1) for c in chunks]
    total = sum(weights)
    t = 0.0
    lines = []
    for i, (chunk, w) in enumerate(zip(chunks, weights), start=1):
        end = duration if i == len(chunks) else t + duration * w / total
        lines.append(f"{i}\n{_fmt(t)} --> {_fmt(end)}\n{chunk}\n")
        t = end
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
