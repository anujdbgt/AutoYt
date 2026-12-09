"""MythShorts orchestrator: topic -> script -> voice -> images -> video -> captions -> music -> upload.

Each stage skips itself if its output file already exists, so a failed run resumes where it stopped.
To redo a stage, delete its output in the Short's folder and run again.

    python run.py                 # daily.count Shorts (config.yaml), each to a private upload
    python run.py --count 3       # make 3 Shorts this run
    python run.py --topic 2       # a specific topic id (any status)
    python run.py --no-upload     # stop before uploading
    python run.py --add-topics 10 # ask Claude for 10 new topics, then stop
    python run.py --group-topics  # put topics without a collection into one, then stop
    python run.py --longform "Shiva's Family and Lore"   # long-form from that collection's finished Shorts

After the Shorts, each run also builds and uploads any long-form that is due (see longform: in config.yaml).

Other channels live in channels/<name>/config.yaml, e.g. the Reddit-story channel Sach Ya Bhram:
    python run.py --channel sach_ya_bhram              # a new story when fewer than daily.buffer_days are queued
    python run.py --channel sach_ya_bhram --count 1    # make one story now, whatever the queue
    python run.py --channel sach_ya_bhram --no-upload  # build the videos but don't upload
    python run.py --channel sach_ya_bhram --story ID   # make this story from stories.csv
Stories come from channels/sach_ya_bhram/inbox/stories_to_add.txt (see SETUP_SACH_YA_BHRAM.md).
    python run.py --channel sach_ya_bhram --signin     # sign in to this channel's YouTube account, then stop

When fewer than topics.min_todo 'todo' topics are left, Claude adds new ones automatically (config.yaml).
"""
import argparse
import os
import sys
import traceback
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from pipeline import captions, images, longform, music, script, stories, topics, upload, video, voice  # noqa: E402
from pipeline.common import cfg, log, set_channel  # noqa: E402
from pipeline.script import NeedsReview  # noqa: E402

set_status = topics.set_status


def pick_topic(tid: str | None, skip=()) -> dict | None:
    rows = topics.read()
    if tid:
        return next((r for r in rows if r["id"] == tid), None)
    todo = [r for r in rows if r["status"] == "todo" and r["id"] not in skip]
    # 1. festival topics whose publish_by date is within lead_days (soonest first)
    # 2. evergreen topics in file order (no date, or the date has passed)
    # 3. festival topics further away, which wait until their window opens unless nothing else is left
    today = date.today()
    lead = (today + timedelta(days=cfg()["topics"].get("lead_days", 10))).isoformat()
    by_date = lambda r: r["publish_by"]  # noqa: E731
    due = sorted((r for r in todo if today.isoformat() <= r["publish_by"] <= lead), key=by_date)
    evergreen = [r for r in todo if not r["publish_by"] or r["publish_by"] < today.isoformat()]
    later = sorted((r for r in todo if r["publish_by"] > lead), key=by_date)
    return (due + evergreen + later or [None])[0]


def folder_for(t: dict) -> Path:
    # Reuse an unfinished folder for this topic so a failed run resumes.
    existing = sorted((ROOT / "output").glob(f"*_{t['id']}"))
    out = existing[-1] if existing else ROOT / "output" / f"{date.today()}_{t['id']}"
    out.mkdir(parents=True, exist_ok=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", help="topic id from topics.csv")
    ap.add_argument("--no-upload", action="store_true", help="stop before uploading")
    ap.add_argument("--count", type=int, metavar="N", help="make N Shorts this run (default: daily.count in config)")
    ap.add_argument("--add-topics", type=int, metavar="N", help="ask Claude for N new topics, then stop")
    ap.add_argument("--group-topics", action="store_true",
                    help="ask Claude to put topics without a collection into one, then stop")
    ap.add_argument("--longform", metavar="COLLECTION",
                    help="build (and upload) a long-form video from a collection's finished Shorts, then stop")
    ap.add_argument("--ids", help="with --longform: use these topic ids instead, e.g. 1,2,5")
    ap.add_argument("--channel", help="run another channel from channels/<name>/ (default: config.yaml)")
    ap.add_argument("--story", help="with --channel: make this story id from stories.csv")
    ap.add_argument("--signin", action="store_true", help="with --channel: sign in to YouTube, then stop")
    args = ap.parse_args()

    if args.channel:
        set_channel(args.channel)
        if cfg().get("type") == "reddit_stories":
            return stories.main(args)
        log(f"Channel type '{cfg().get('type')}' is not supported.")
        return 1

    if args.longform:
        ids = [i.strip() for i in args.ids.split(",")] if args.ids else None
        longform.build(args.longform, do_upload=not args.no_upload, ids=ids)
        return 0

    if args.group_topics:
        n = topics.group()
        log(f"Grouped {n} topics. See them with: python tools\\longform_report.py")
        return 0
    if args.add_topics:
        added = topics.refill(args.add_topics)
        log(f"Added {len(added)} topics to topics.csv. Edit or delete any you don't want.")
        return 0
    if args.topic:
        return make_one(pick_topic(args.topic), args.no_upload)

    count = args.count or cfg().get("daily", {}).get("count", 1)
    made, result = [], 0
    for i in range(count):
        topics.refill_if_low()
        t = pick_topic(None, skip=made)
        if not t:
            log("No topic to make. Add rows with status 'todo' to topics.csv, or run: python run.py --add-topics 10")
            return 1
        if count > 1:
            log(f"##### Short {i + 1} of {count}")
        made.append(t["id"])
        result = make_one(t, args.no_upload)
        if result == 1:  # a real failure (not needs_review): stop, so we don't burn through the queue
            break
    if cfg()["longform"].get("auto", True):
        longform.run_due(do_upload=not args.no_upload)  # builds at most one; never fails the run
    return result


def make_one(t: dict | None, no_upload: bool) -> int:
    """Make one Short. 0 = done, 1 = failed (rerun resumes), 2 = needs review."""
    if not t:
        log("Topic not found in topics.csv.")
        return 1
    out = folder_for(t)
    log(f"=== Topic {t['id']}: {t['topic']} -> {out.name}")
    try:
        s = script.make(t, out)
        a = voice.make(s, out)
        imgs = images.make(s, out)
        v = video.make(s, a, imgs, out)
        f = captions.make(s, v, out)
        f = music.make(s, f, out)
        if no_upload:
            log(f"Finished without upload: {f}")
            return 0
        upload.make(s, f, out)
        set_status(t["id"], "done")
        log("=== Done. Review it in YouTube Studio and publish.\n" + upload.links(out))
        return 0
    except NeedsReview as e:
        set_status(t["id"], "needs_review")
        log(f"NEEDS REVIEW: {e}")
        return 2
    except Exception:
        log("FAILED:\n" + traceback.format_exc())
        log("Fix the problem and run again; finished stages are skipped.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
