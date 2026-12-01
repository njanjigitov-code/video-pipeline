"""Небольшие обёртки над ffmpeg/ffprobe."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


def require_ffmpeg() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise FFmpegError(f"Не найден {tool}. Установите FFmpeg и добавьте его в PATH.")


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-15:])
        raise FFmpegError(f"Команда завершилась с ошибкой:\n{' '.join(cmd)}\n\n{tail}")


def media_duration(path: Path) -> float:
    """Длительность аудио/видео в секундах."""
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise FFmpegError(f"ffprobe не смог прочитать {path}: {proc.stderr.strip()}")
    return float(json.loads(proc.stdout)["format"]["duration"])
