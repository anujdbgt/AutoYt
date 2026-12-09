"""Show which YouTube channel the pipeline is signed in to, and what YouTube says about each upload.

    python tools\\youtube_check.py
    python tools\\youtube_check.py --signin   # forget the saved sign-in and sign in again (browser opens)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pipeline.common import load_json  # noqa: E402
from pipeline.upload import TOKEN, channel, video_status, yt  # noqa: E402

if "--signin" in sys.argv and TOKEN.exists():
    TOKEN.unlink()
    print("Removed token.json; a browser window opens to sign in. Pick the account that owns your channel.")

y = yt()
ch = channel(y)
print(f"Signed in to channel: {ch['title']}  (https://studio.youtube.com/channel/{ch['id']})\n")

uploads = sorted((ROOT / "output").glob("*/upload.json"))
if not uploads:
    print("No uploads recorded in output/.")
for p in uploads:
    vid = load_json(p)["id"]
    st = video_status(vid, y)
    print(f"{p.parent.name}  video {vid}")
    if st is None:
        print("  NOT FOUND from this account: deleted, or uploaded to a different channel/account.\n")
        continue
    other = "" if st["channel_id"] == ch["id"] else "   <-- a DIFFERENT channel than the one signed in"
    print(f"  channel:    {st['channel']}{other}")
    print(f"  title:      {st['title']}")
    print(f"  privacy:    {st['privacy']}")
    print(f"  upload:     {st['upload_status']}" + (f"  rejection: {st['rejection']}" if st["rejection"] else "")
          + (f"  failure: {st['failure']}" if st["failure"] else ""))
    print(f"  processing: {st['processing']}")
    print(f"  studio:     https://studio.youtube.com/video/{vid}/edit\n")
