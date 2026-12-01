"""Создаёт тестовые картинки и «озвучку» (тон), чтобы проверить сборку без своих файлов."""

from pathlib import Path
import subprocess

DEMO = Path(__file__).parent / "demo"
DEMO.mkdir(exist_ok=True)

colors = ["0x1e3a8a", "0x065f46", "0x7c2d12"]
for i, c in enumerate(colors, 1):
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c={c}:s=1080x1920",
                    "-frames:v", "1", str(DEMO / f"scene_{i}.png")], check=True,
                   capture_output=True)

subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=6",
                str(DEMO / "voice.mp3")], check=True, capture_output=True)
print(f"Демо-файлы созданы в {DEMO}")
