"""Step 3: voice each scene with Sarvam Bulbul v3 and join the clips."""
import base64
import csv
import os

import requests
from dotenv import load_dotenv

from .common import ROOT, cfg, duration, ffmpeg, load_json, log, save_json

load_dotenv(ROOT / ".env")
URL = "https://api.sarvam.ai/text-to-speech"


def pronunciation_map() -> list[tuple[str, str]]:
    p = ROOT / "pronunciation.csv"
    if not p.exists():
        return []
    rows = [(r["word"].strip(), r["say"].strip()) for r in csv.DictReader(open(p, encoding="utf-8-sig"))
            if r.get("word") and r.get("say")]
    return sorted(rows, key=lambda r: -len(r[0]))  # longest first


def apply_pronunciation(text: str) -> str:
    for word, say in pronunciation_map():
        text = text.replace(word, say)
    return text


def tts(text: str, path, speaker=None, pace=None) -> None:
    v = cfg()["voice"]
    key = os.environ.get("SARVAM_API_KEY")
    if not key or key == "your_key_here":
        raise RuntimeError("SARVAM_API_KEY missing: put it in .env")
    r = requests.post(URL, timeout=120,
                      headers={"api-subscription-key": key},
                      json={"text": text, "target_language_code": "hi-IN",
                            "model": "bulbul:v3", "speaker": speaker or v["speaker"],
                            "pace": pace or v["pace"], "speech_sample_rate": v["sample_rate"]})
    if r.status_code >= 400:
        raise RuntimeError(f"Sarvam TTS error {r.status_code}: {r.text[:500]}")
    audio = base64.b64decode("".join(r.json()["audios"]))
    with open(path, "wb") as f:
        f.write(audio)


def make(s: dict, out):
    wav, tim = out / "voice.wav", out / "timings.json"
    if wav.exists() and tim.exists():
        return wav

    v = cfg()["voice"]
    vdir = out / "voice"
    vdir.mkdir(exist_ok=True)
    scenes, t = [], 0.0
    n = len(s["scenes"])
    for i, sc in enumerate(s["scenes"], 1):
        raw, padded = vdir / f"{i:02}.wav", vdir / f"{i:02}p.wav"
        if not raw.exists():
            log(f"voice: scene {i}/{n}")
            tts(apply_pronunciation(sc["narration"]), raw)
        pad = v["pause"] + (v["end_pause"] if i == n else 0)
        ffmpeg(["-i", raw, "-af", f"apad=pad_dur={pad}", "-ar", v["sample_rate"], "-ac", "1",
                "-c:a", "pcm_s16le", padded])
        speech, total = duration(raw), duration(padded)
        scenes.append({"scene": i, "start": round(t, 3), "end": round(t + total, 3),
                       "duration": round(total, 3), "speech": round(speech, 3)})
        t += total

    (vdir / "list.txt").write_text("".join(f"file '{i:02}p.wav'\n" for i in range(1, n + 1)), encoding="utf-8")
    ffmpeg(["-f", "concat", "-safe", "0", "-i", vdir / "list.txt", "-c:a", "pcm_s16le", wav])
    save_json(tim, {"scenes": scenes, "total": round(t, 3)})
    log(f"voice: {t:.1f}s total")
    if not 45 <= t <= 58:
        log(f"  voice warning: length {t:.1f}s is outside 45-58s")
    return wav


def timings(out) -> dict:
    return load_json(out / "timings.json")
