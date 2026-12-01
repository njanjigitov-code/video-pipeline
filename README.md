# video-pipeline

Python-скрипты для автоматической сборки вертикальных YouTube Shorts (1080×1920):
картинки с эффектом Ken Burns + озвучка + фоновая музыка + субтитры «вшитые» в кадр.

## Требования
- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html) в PATH

## Быстрый старт
```bash
python examples/make_demo_assets.py
python -m shorts_builder build examples/demo/project.json
# -> output/demo_short.mp4
```

## Свой ролик
Создайте папку с картинками, файлом озвучки и `project.json`:

```json
{
  "title": "Absurd History #1",
  "script": "Текст озвучки — из него строятся субтитры",
  "voiceover": "voice.mp3",
  "images_dir": "images",
  "music": "music.mp3",
  "music_volume": 0.12,
  "output": "short.mp4"
}
```

Длина ролика = длине озвучки, картинки делят её поровну, субтитры распределяются
по времени пропорционально длине фраз.

## Структура
```
shorts_builder/
  builder.py       # сборка сцен, склейка, микширование аудио, субтитры
  subtitles.py     # генерация .srt из сценария
  ffmpeg_utils.py  # обёртки над ffmpeg/ffprobe
  __main__.py      # CLI
examples/          # демо-проект
```

## Лицензия
[MIT](LICENSE)
