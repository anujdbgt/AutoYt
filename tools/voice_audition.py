"""Step 3.5: voice one script with several speakers and paces so you can pick the narrator.

    python tools\\voice_audition.py output\\2026-11-12_1
    python tools\\voice_audition.py output\\2026-11-12_1 --speakers shubh aditya --paces 1.0 1.05
    python tools\\voice_audition.py output\\sach_ya_bhram\\<story> --channel sach_ya_bhram   # its voice pool

Writes output\\<short>\\audition\\<speaker>_<pace>.wav. Listen, then set voice.speaker/pace in config.yaml.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.common import cfg, load_json, log, set_channel  # noqa: E402
from pipeline.voice import apply_pronunciation, tts  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("short_folder")
ap.add_argument("--speakers", nargs="+")
ap.add_argument("--paces", nargs="+", type=float, default=[0.95, 1.0, 1.1])
ap.add_argument("--channel", help="use this channel's settings and its voice pool as the default speakers")
a = ap.parse_args()
set_channel(a.channel)
pool = [v["speaker"] for v in cfg()["voice"].get("pool", [])]
a.speakers = a.speakers or pool or ["shubh", "aditya", "rahul", "priya", "kavya"]

folder = Path(a.short_folder)
if (folder / "story.json").exists():  # a Reddit story: audition part 1
    scenes = load_json(folder / "story.json")["parts"][0]["scenes"]
else:
    scenes = load_json(folder / "script.json")["scenes"]
text = apply_pronunciation(" ".join(sc["narration"] for sc in scenes))
dest = folder / "audition"
dest.mkdir(exist_ok=True)
for sp in a.speakers:
    for pace in a.paces:
        p = dest / f"{sp}_{pace}.wav"
        if p.exists():
            continue
        log(f"{sp} @ {pace}")
        try:
            tts(text, p, speaker=sp, pace=pace)
        except Exception as e:
            log(f"  failed: {e}")
print(f"Listen in {dest}")
