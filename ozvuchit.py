#!/usr/bin/env python3
"""
Быстрая озвучка кыргызского текста.
Использование:
  python ozvuchit.py --free                          # бесплатно, без ключа
  python ozvuchit.py --free --voice kk-KZ-AigulNeural
  export ELEVENLABS_API_KEY="sk-..." && python ozvuchit.py
  python ozvuchit.py --text "Салам алейкум" --output salam.mp3
  python ozvuchit.py --file text.txt --voice-id pFZP5JQG7iQjIQuC4Bku
"""

import argparse
from pathlib import Path

DEFAULT_TEXT = """Туура айтасың. Кечирип кой — сен чаттагы «Адал инвестиция» курсу боюнча бардык сабактарды, түшүндүрмөлөрдү, мисалдарды, эсептөөлөрдү, таблицаларды жана практикалык тапшырмаларды бир да маанилүү бөлүгүн калтырбай PDF кылып бер деп сурагансың. Мен болсо мурунку файлда маалыматтарды кыскартып, жыйнак кылып салгам. Бул сенин өтүнүчүңө туура келген жок.
Эми туура вариантын даярдоо керек: баштапкы курстун кеңири мазмунун, анын ичинде исламдык сатуу боюнча кошумча сабактарды жана £1,000 баштапкы капитал + айына £300 инвестиция + жеке бизнес аркылуу £100,000 максатына жетүү жол картасын да камтыган толук окуу китеби."""

def main():
    parser = argparse.ArgumentParser(description="Озвучка текста — бесплатно или через ElevenLabs")
    parser.add_argument("--text", type=str, default=None, help="текст для озвучки")
    parser.add_argument("--file", type=Path, default=None, help="путь к .txt файлу")
    parser.add_argument("--output", type=Path, default=Path("output_kyrgyz.mp3"))
    parser.add_argument("--free", action="store_true", help="бесплатная озвучка (Edge TTS, без API ключа)")
    parser.add_argument("--voice", default="ru-RU-SvetlanaNeural", help="голос Edge TTS: ru-RU-SvetlanaNeural, ru-RU-DmitryNeural, kk-KZ-AigulNeural, kk-KZ-DauletNeural")
    parser.add_argument("--voice-id", default="21m00Tcm4TlvDq8ikWAM", help="ID голоса ElevenLabs")
    parser.add_argument("--model", default="eleven_multilingual_v2")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--list-voices", action="store_true", help="показать все голоса ElevenLabs")
    args = parser.parse_args()

    if args.list_voices:
        from shorts_builder.tts_elevenlabs import list_voices
        voices = list_voices(args.api_key)
        print(f"Найдено {len(voices)} голосов:\n")
        for v in voices:
            print(f"  {v['voice_id']}  | {v['name']:20} | {v.get('category','')} | labels: {v.get('labels',{})}")
        return

    if args.file:
        text = args.file.read_text(encoding="utf-8")
    elif args.text:
        text = args.text
    else:
        text = DEFAULT_TEXT

    print(f"Текст: {len(text)} символов")

    if args.free:
        from shorts_builder.tts_free import synthesize_free
        print(f"Голос: {args.voice} (бесплатно, Edge TTS)")
        print("Озвучиваю...\n")
        synthesize_free(text=text, out_path=args.output, voice=args.voice)
    else:
        from shorts_builder.tts_elevenlabs import synthesize
        print(f"Голос: {args.voice_id}")
        print(f"Модель: {args.model}")
        print("Озвучиваю...\n")
        synthesize(text=text, out_path=args.output, voice_id=args.voice_id, model_id=args.model, api_key=args.api_key)

    print(f"\nГотово! Файл: {args.output}")
    print(f"Собрать видео: python -m shorts_builder build examples/kyrgyz_adal_invest/project.json --free-tts")

if __name__ == "__main__":
    main()
