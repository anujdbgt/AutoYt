"""Step 7: quiet background music from your YouTube Audio Library tracks."""
import csv
import random
import shutil

from .common import ROOT, cfg, data_path, duration, ffmpeg, load_json, log, save_json


def tracks() -> list[dict]:
    p = data_path("music.list", "music.csv")
    if not p.exists():
        return []
    return [r for r in csv.DictReader(open(p, encoding="utf-8-sig"))
            if r.get("file") and (ROOT / "music" / r["file"]).exists()]


def pick(mood: str) -> str | None:
    all_t = tracks()
    if not all_t:
        return None
    HISTORY = data_path("music.history", "music/history.json")
    recent = load_json(HISTORY) if HISTORY.exists() else []
    avoid = set(recent[-cfg()["music"]["avoid_last"]:])
    pool = ([t for t in all_t if t["mood"].strip().lower() == mood and t["file"] not in avoid]
            or [t for t in all_t if t["file"] not in avoid] or all_t)
    choice = random.choice(pool)["file"]
    save_json(HISTORY, (recent + [choice])[-50:])
    return choice


def make(s: dict, video, out):
    final = out / "final_music.mp4"
    if final.exists():
        return final
    track = pick(s.get("music_mood", "calm"))
    if not track:
        log("music: no tracks in music.csv, skipping music")
        shutil.copy(video, final)
        return final
    m = cfg()["music"]
    D = duration(video)
    log(f"music: {track}")
    (out / "music.txt").write_text(track, encoding="utf-8")
    ffmpeg(["-i", video, "-stream_loop", "-1", "-i", ROOT / "music" / track,
            "-filter_complex",
            f"[1:a]volume={m['volume']},afade=t=out:st={max(D - m['fade_out'], 0):.2f}:d={m['fade_out']}[m];"
            f"[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", final])
    return final
