# video-pipeline

Python-скрипты для автоматической сборки вертикальных YouTube Shorts (1080×1920):
картинки с эффектом Ken Burns + озвучка + фоновая музыка + субтитры «вшитые» в кадр.

## Требования
- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html) в PATH
- Для озвучки: [ElevenLabs API ключ](https://elevenlabs.io/app/settings/api-keys)

## Быстрый старт
```bash
python examples/make_demo_assets.py
python -m shorts_builder build examples/demo/project.json
# -> output/demo_short.mp4
```

## 🎙️ Озвучка через ElevenLabs

### 1. Получи API ключ
Зайди на https://elevenlabs.io/app/settings/api-keys → Create API Key → скопируй `sk-...`

### 2. Установи ключ
```bash
export ELEVENLABS_API_KEY="sk-..."
# Windows: set ELEVENLABS_API_KEY=sk-...
```

### 3. Озвучь текст (3 способа)

**Способ A — Готовый скрипт для кыргызского текста:**
```bash
python ozvuchit.py
# или с параметрами:
python ozvuchit.py --text "Салам алейкум" --output salam.mp3 --voice-id pNInz6obpgDQGcFmaJgB
python ozvuchit.py --file text.txt --output voice.mp3
python ozvuchit.py --list-voices  # список всех голосов
```

**Способ B — CLI команда:**
```bash
python -m shorts_builder tts "Туура айтасың. Кечирип кой..." -o voice.mp3
python -m shorts_builder tts @text.txt -o voice.mp3 --voice-id pNInz6obpgDQGcFmaJgB
python -m shorts_builder voices  # список голосов
```

**Способ C — Браузер (без установки):**
Открой `web_tts.html` в браузере → вставь API ключ → вставь текст → нажми «Озвучить»

### 4. Авто-озвучка при сборке видео
Если в `project.json` нет `voiceover`, но есть `tts` блок — озвучка сгенерируется автоматически:

```json
{
  "title": "Адал инвестиция",
  "script": "Туура айтасың. Кечирип кой...",
  "voiceover": null,
  "tts": {
    "voice_id": "21m00Tcm4TlvDq8ikWAM",
    "model_id": "eleven_multilingual_v2"
  },
  "images_dir": "images",
  "output": "output/video.mp4"
}
```
```bash
python -m shorts_builder build examples/kyrgyz_adal_invest/project.json
```

### Рекомендуемые голоса для кыргызского
| Голос | ID | Описание |
|-------|----|----------|
| Rachel | `21m00Tcm4TlvDq8ikWAM` | женский, мягкий (по умолчанию) |
| Adam | `pNInz6obpgDQGcFmaJgB` | мужской, глубокий |
| Antoni | `ErXwobaYiN019PkySvjV` | мужской, теплый |
| Lily | `pFZP5JQG7iQjIQuC4Bku` | женский, молодой |

Модель `eleven_multilingual_v2` поддерживает кыргызский, русский, турецкий и 29 языков.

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
  builder.py         # сборка сцен, склейка, микширование аудио, субтитры
  subtitles.py       # генерация .srt из сценария
  ffmpeg_utils.py    # обёртки над ffmpeg/ffprobe
  tts_elevenlabs.py  # озвучка через ElevenLabs API
  __main__.py        # CLI
examples/
  demo/              # демо-проект
  kyrgyz_adal_invest/ # пример с кыргызским текстом + авто-озвучка
ozvuchit.py          # быстрый скрипт озвучки
web_tts.html         # браузерная озвучка (без установки Python)
```

## Лицензия
[MIT](LICENSE)
