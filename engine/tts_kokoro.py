"""Free local text-to-speech (Kokoro-82M, Apache-2.0) — natural voices, no internet, no cost.
  tts_kokoro.py --voice bm_george --speed 1.0 --text "..." --out line.wav
  tts_kokoro.py --list
Model files live in ../voice-models (kokoro-v1.0.onnx + voices-v1.0.bin from thewh1teagle/kokoro-onnx releases)."""
import argparse, pathlib, soundfile as sf
from kokoro_onnx import Kokoro
M = pathlib.Path(__file__).resolve().parent.parent / "voice-models"
ap = argparse.ArgumentParser(); ap.add_argument("--voice", default="bm_george"); ap.add_argument("--speed", type=float, default=1.0)
ap.add_argument("--text"); ap.add_argument("--out"); ap.add_argument("--list", action="store_true"); ap.add_argument("--lang", default=None)
a = ap.parse_args()
k = Kokoro(str(M / "kokoro-v1.0.onnx"), str(M / "voices-v1.0.bin"))
if a.list:
    print(" ".join(sorted(k.get_voices()))); raise SystemExit
lang = a.lang or ("en-gb" if a.voice.startswith("b") else "en-us")
samples, sr = k.create(a.text, voice=a.voice, speed=a.speed, lang=lang)
sf.write(a.out, samples, sr); print(a.out)
