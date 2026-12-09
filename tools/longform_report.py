"""Which Shorts belong together, and which collections have enough for a long-form video.

    python tools\\longform_report.py              # all collections
    python tools\\longform_report.py "Shiva"      # only collections whose name contains "Shiva"

Collections come from the `collection` column in topics.csv. A Short counts as finished when its
output folder has final_music.mp4.
"""
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pipeline import longform, topics  # noqa: E402
from pipeline.common import cfg, duration, load_json  # noqa: E402


def short_info(tid: str) -> dict:
    folders = sorted((ROOT / "output").glob(f"*_{tid}"))
    if not folders:
        return {}
    out = folders[-1]
    info = {"folder": out.name}
    video = out / "final_music.mp4"
    if video.exists():
        info["seconds"] = duration(video)
    if (out / "upload.json").exists():
        info["youtube"] = load_json(out / "upload.json")["id"]
    return info


need = cfg().get("longform", {}).get("min_shorts", 6)
match = sys.argv[1].lower() if len(sys.argv) > 1 else ""
due_now = set(longform.due())
groups = defaultdict(list)
for r in topics.read():
    groups[r["collection"] or "(no collection yet: run python run.py --group-topics)"].append(r)

for name in sorted(groups, key=lambda n: (-len(groups[n]), n)):
    if match not in name.lower():
        continue
    rows = groups[name]
    infos = {r["id"]: short_info(r["id"]) for r in rows}
    done = [r for r in rows if "seconds" in infos[r["id"]]]
    secs = sum(infos[r["id"]]["seconds"] for r in done)
    ev = next((r for r in rows if r.get("event_date")), None)
    if longform.built(name):
        u = load_json(longform.folder(name) / "upload.json")
        state = f"LONG-FORM UPLOADED: {u['studio']}"
    elif name in due_now:
        state = "long-form DUE: builds on the next run"
    elif ev:
        state = f"festival {ev['event']} {ev['event_date']}: long-form builds about a week before"
    else:
        state = "READY for long-form" if len(done) >= need else f"needs {need - len(done)} more finished"
    print(f"\n{name}  ·  {len(done)}/{len(rows)} finished, {secs / 60:.1f} min  ·  {state}")
    for r in rows:
        i = infos[r["id"]]
        mark = "✓" if "seconds" in i else " "
        extra = f"  {i['seconds']:.0f}s" if "seconds" in i else ""
        extra += f"  yt:{i['youtube']}" if "youtube" in i else ""
        print(f"  [{mark}] {r['id']:>3} {r['status']:<12} {r['topic']}{extra}")
