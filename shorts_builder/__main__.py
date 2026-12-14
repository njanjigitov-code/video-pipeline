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
    b.add_argument("--free-tts", action="store_true", help="использовать бесплатную озвучку (Edge TTS) если voiceover отсутствует")

    t = sub.add_parser("tts", help="озвучить текст (ElevenLabs или бесплатно)")
    t.add_argument("text", help="текст для озвучки (или путь к .txt файлу с префиксом @)")
    t.add_argument("-o", "--output", type=Path, default=Path("voiceover.mp3"), help="выходной mp3 файл")
    t.add_argument("--free", action="store_true", help="бесплатная озвучка без API ключа (Edge TTS)")
    t.add_argument("--voice-id", default="21m00Tcm4TlvDq8ikWAM", help="ID голоса ElevenLabs")
    t.add_argument("--edge-voice", default="ru-RU-SvetlanaNeural", help="голос Edge TTS (ru-RU-SvetlanaNeural, kk-KZ-AigulNeural и т.д.)")
    t.add_argument("--model", default="eleven_multilingual_v2", help="модель (eleven_multilingual_v2 для кыргызского)")
    t.add_argument("--api-key", default=None, help="ElevenLabs API ключ (или env ELEVENLABS_API_KEY)")
    t.add_argument("--stability", type=float, default=0.5)
    t.add_argument("--similarity", type=float, default=0.75)
    t.add_argument("--style", type=float, default=0.0)
    t.add_argument("--speed", type=float, default=1.0)

    v = sub.add_parser("voices", help="список голосов ElevenLabs")
    v.add_argument("--api-key", default=None)

    args = parser.parse_args(argv)

    try:
        if args.command == "build":
            build(args.config, use_free_tts=args.free_tts)
        elif args.command == "tts":
            text = args.text
            if text.startswith("@"):
                text = Path(text[1:]).read_text(encoding="utf-8")
            if args.free:
                from .tts_free import synthesize_free
                synthesize_free(text=text, out_path=args.output, voice=args.edge_voice)
            else:
                from .tts_elevenlabs import synthesize
                synthesize(
                    text=text,
                    out_path=args.output,
                    voice_id=args.voice_id,
                    model_id=args.model,
                    api_key=args.api_key,
                    stability=args.stability,
                    similarity_boost=args.similarity,
                    style=args.style,
                    speed=args.speed,
                )
        elif args.command == "voices":
            from .tts_elevenlabs import list_voices
            voices = list_voices(args.api_key)
            for vo in voices:
                print(f"{vo['voice_id']}  {vo['name']}  ({vo.get('category','')})")
    except (FFmpegError, FileNotFoundError, ValueError, RuntimeError) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
