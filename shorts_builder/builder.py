"""Сборка Short: картинки (Ken Burns) + озвучка + музыка + субтитры."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .ffmpeg_utils import media_duration, require_ffmpeg, run
from .subtitles import build_srt

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


@dataclass
class ProjectConfig:
    title: str
    script: str
    voiceover: str | None = None
    images: list[str] = field(default_factory=list)
    images_dir: str | None = None
    music: str | None = None
    music_volume: float = 0.12
    width: int = 1080
    height: int = 1920
    fps: int = 30
    words_per_line: int = 4
    font_size: int = 16
    output: str = "output.mp4"
    # ElevenLabs TTS
    tts: dict | None = None  # {voice_id, model_id, api_key, stability, similarity_boost, style, speed}

    @classmethod
    def load(cls, path: Path) -> "ProjectConfig":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(**data)


def _resolve(base: Path, p: str | None) -> Path | None:
    if p is None:
        return None
    q = Path(p)
    return q if q.is_absolute() else (base / q).resolve()


def collect_images(cfg: ProjectConfig, base: Path) -> list[Path]:
    images = [_resolve(base, p) for p in cfg.images]
    if cfg.images_dir:
        d = _resolve(base, cfg.images_dir)
        images += sorted(p for p in d.iterdir() if p.suffix.lower() in IMAGE_EXT)
    if not images:
        raise ValueError("Не указано ни одной картинки (images или images_dir)")
    for p in images:
        if not p.exists():
            raise FileNotFoundError(p)
    return images


def render_scene(img: Path, out: Path, seconds: float, cfg: ProjectConfig, zoom_in: bool) -> None:
    """Один кадр -> клип с плавным наездом/отъездом (эффект Ken Burns)."""
    frames = max(int(round(seconds * cfg.fps)), 1)
    w, h = cfg.width, cfg.height
    z = (f"1+0.12*on/{frames}" if zoom_in else f"1.12-0.12*on/{frames}")
    vf = (
        f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,"
        f"crop={w * 2}:{h * 2},"
        f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={w}x{h}:fps={cfg.fps},format=yuv420p"
    )
    run(["ffmpeg", "-y", "-loop", "1", "-i", str(img), "-vf", vf,
         "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", str(out)])


def build(config_path: Path, use_free_tts: bool = False) -> Path:
    require_ffmpeg()
    base = config_path.parent.resolve()
    cfg = ProjectConfig.load(config_path)

    # Авто-озвучка если voiceover не указан
    voice = _resolve(base, cfg.voiceover) if cfg.voiceover else None
    if voice is None or not voice.exists():
        if cfg.tts is not None or cfg.script:
            tts_cfg = cfg.tts or {}
            auto_voice = base / "_auto_voiceover.mp3"
            # Бесплатный режим: Edge TTS без API ключа
            if use_free_tts or tts_cfg.get("engine") == "free" or tts_cfg.get("free"):
                from .tts_free import synthesize_free
                print("🎙️  Генерирую озвучку (бесплатно, Edge TTS)...")
                voice = synthesize_free(
                    text=cfg.script,
                    out_path=auto_voice,
                    voice=tts_cfg.get("voice", tts_cfg.get("edge_voice", "ru-RU-SvetlanaNeural")),
                )
            else:
                from .tts_elevenlabs import synthesize as tts_synthesize
                print("🎙️  Генерирую озвучку через ElevenLabs...")
                voice = tts_synthesize(
                    text=cfg.script,
                    out_path=auto_voice,
                    voice_id=tts_cfg.get("voice_id", "21m00Tcm4TlvDq8ikWAM"),
                    model_id=tts_cfg.get("model_id", "eleven_multilingual_v2"),
                    api_key=tts_cfg.get("api_key"),
                    stability=tts_cfg.get("stability", 0.5),
                    similarity_boost=tts_cfg.get("similarity_boost", 0.75),
                    style=tts_cfg.get("style", 0.0),
                    speed=tts_cfg.get("speed", 1.0),
                )
        else:
            raise FileNotFoundError(f"Не найден voiceover: {cfg.voiceover} и нет tts конфига")
    music = _resolve(base, cfg.music)
    out = _resolve(base, cfg.output)
    images = collect_images(cfg, base)
    duration = media_duration(voice)
    per_scene = duration / len(images)

    with tempfile.TemporaryDirectory() as tmp_s:
        tmp = Path(tmp_s)
        scenes = []
        for i, img in enumerate(images):
            clip = tmp / f"scene_{i:03}.mp4"
            print(f"[{i + 1}/{len(images)}] {img.name}")
            render_scene(img, clip, per_scene, cfg, zoom_in=(i % 2 == 0))
            scenes.append(clip)

        concat_list = tmp / "scenes.txt"
        concat_list.write_text("".join(f"file '{p.as_posix()}'\n" for p in scenes), encoding="utf-8")
        video = tmp / "video.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
             "-c", "copy", str(video)])

        srt = build_srt(cfg.script, duration, tmp / "subs.srt", cfg.words_per_line)
        style = (f"FontName=Arial,FontSize={cfg.font_size},Bold=1,PrimaryColour=&H00FFFFFF,"
                 f"OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=0,"
                 f"Alignment=2,MarginV=90")
        srt_arg = srt.as_posix().replace(":", r"\:")
        vf = f"subtitles='{srt_arg}':force_style='{style}'"

        cmd = ["ffmpeg", "-y", "-i", str(video), "-i", str(voice)]
        if music:
            cmd += ["-stream_loop", "-1", "-i", str(music)]
            af = (f"[2:a]volume={cfg.music_volume}[bg];"
                  f"[1:a][bg]amix=inputs=2:duration=first:dropout_transition=0[a]")
            cmd += ["-filter_complex", af, "-map", "0:v", "-map", "[a]"]
        else:
            cmd += ["-map", "0:v", "-map", "1:a"]
        cmd += ["-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.3f}",
                "-movflags", "+faststart", str(out)]
        out.parent.mkdir(parents=True, exist_ok=True)
        run(cmd)

    print(f"Готово: {out} ({duration:.1f} c)")
    return out
