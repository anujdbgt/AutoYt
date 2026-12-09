"""Print the tags and hashtags the pipeline would use for a Short, to paste into YouTube Studio
(e.g. for Shorts uploaded before the tag update).

    python tools\tags.py 2                    # topic id
    python tools\tags.py output\2026-11-11_2  # or the folder
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pipeline import upload  # noqa: E402
from pipeline.common import load_json  # noqa: E402

arg = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
out = Path(arg) if Path(arg).is_dir() else max((ROOT / "output").glob(f"*_{arg}"), default=None)
if not out:
    sys.exit(f"No output folder for '{arg}'")
s = load_json(out / "script.json")
print(f"{out.name}: {s['title']}\n\nTags (Studio -> Show more -> Tags, paste as is):")
print(", ".join(upload.video_tags(s)))
print("\nDescription (hashtags are on the last line):\n")
print(upload.description(s))
