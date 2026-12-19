"""Проверка микрофона: python -m tools.mic_test
Показывает список микрофонов, записывает тишину и вашу речь, проигрывает запись обратно."""
import math
import sys
import wave
from array import array

import sounddevice as sd

RATE = 16000


def stats(data):
    a = array("h", data)
    mean = sum(a) / len(a)
    rms = math.sqrt(sum((x - mean) ** 2 for x in a) / len(a))
    peak = max(abs(x - mean) for x in a)
    return int(mean), int(rms), int(peak)


def record(seconds, device):
    import time
    need = int(seconds * RATE) * 2
    chunks = []

    def cb(indata, frames, time_info, status):
        chunks.append(bytes(indata))

    # запись через callback — работает со всеми драйверами (MME, WASAPI, WDM-KS)
    with sd.RawInputStream(samplerate=RATE, blocksize=1600, dtype="int16",
                           channels=1, device=device, callback=cb):
        while sum(len(c) for c in chunks) < need:
            time.sleep(0.05)
    return b"".join(chunks)[:need]


def main():
    print("=== МИКРОФОНЫ НА КОМПЬЮТЕРЕ ===")
    default_in = sd.default.device[0]
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            mark = "  <- по умолчанию" if i == default_in else ""
            print(f"  {i:3d}: {d['name']}{mark}")
    choice = input("\nНомер микрофона для проверки (Enter — по умолчанию): ").strip()
    device = int(choice) if choice.isdigit() else None

    print("\n1) Помолчите 3 секунды...")
    silence = record(3, device)
    print("2) Теперь говорите 5 секунд: «Привет, Джарвис, как слышно?» ...")
    speech = record(5, device)

    s_mean, s_rms, s_peak = stats(silence)
    v_mean, v_rms, v_peak = stats(speech)
    print("\n=== РЕЗУЛЬТАТ ===")
    print(f"  Тишина: громкость {s_rms}, пик {s_peak}, сдвиг {s_mean}")
    print(f"  Речь:   громкость {v_rms}, пик {v_peak}, сдвиг {v_mean}")
    ratio = v_rms / max(s_rms, 1)
    print(f"  Речь громче тишины в {ratio:.1f} раза")
    if ratio < 1.5:
        print("  ПЛОХО: голос почти не отличается от шума. Выбран не тот микрофон,")
        print("  он выключен или слишком сильное усиление/шум. Попробуйте другой номер.")
    elif ratio < 3:
        print("  ТАК СЕБЕ: слышит, но шумно. Сядьте ближе или уменьшите усиление микрофона.")
    else:
        print("  ХОРОШО: микрофон слышит вас нормально.")
    if device is not None:
        print(f"\n  Чтобы Джарвис слушал этот микрофон: в tools\\ears.py поставьте MIC_DEVICE = {device}")

    with wave.open("mic_test.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(speech)
    print("\n3) Проигрываю, что услышал микрофон (запись сохранена в mic_test.wav)...")
    import winsound
    winsound.PlaySound("mic_test.wav", winsound.SND_FILENAME)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Ошибка: {e}")
        sys.exit(1)
