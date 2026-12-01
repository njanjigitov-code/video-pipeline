"""CLI: python -m shorts_builder build path/to/project.json"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .builder import build
from .ffmpeg_utils import FFmpegError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="shorts_builder",
                                     description="Сборка вертикальных Shorts из картинок и озвучки")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="собрать видео по project.json")
    b.add_argument("config", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "build":
            build(args.config)
    except (FFmpegError, FileNotFoundError, ValueError) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
