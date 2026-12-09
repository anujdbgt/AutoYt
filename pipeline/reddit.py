"""Story intake for Reddit-story channels: stories you paste in, then Claude picks the next one.

Paste stories into channels/<name>/inbox/stories_to_add.txt: the post's link on one line, then its text,
and a line of ===== between stories. Lines starting with # are ignored. For example:

    https://www.reddit.com/r/Glitch_in_the_Matrix/comments/abc123/the_road_that_looped/
    Last winter I was driving home from my night shift...
    =====
    https://www.reddit.com/r/Thetruthishere/comments/def456/...
    ...

The link is optional; it gives the subreddit for the on-screen credit and stops the same post being added
twice. Other .txt files in the inbox are read the same way (one or more stories each). On each run the
stories are added to channels/<name>/stories.csv (full text in posts/<id>.json), a copy of what was read is
kept in inbox/imported/, and stories_to_add.txt is emptied, ready for the next batch.
"""
import csv
import hashlib
import json
import re
from datetime import date, datetime

from .claude_cli import ask_json
from .common import ROOT, cfg, channel_dir, load_json, log, save_json

FIELDS = ["id", "subreddit", "title", "url", "chars", "added", "status", "note"]
# status: new -> picked (being made) -> done; or rejected (by Claude, with a note) / skipped (by you)
PASTE_FILE = "stories_to_add.txt"
PASTE_HELP = """# Paste stories below: the Reddit link on one line, then the story text.
# Put a line of ===== between stories. Lines starting with # are ignored.
# This file is emptied after each run; a copy is kept in the imported folder.

"""
MIN_CHARS = 300
SEPARATOR = re.compile(r"^\s*={5,}\s*$", re.MULTILINE)
URL = re.compile(r"https?://\S*reddit\.com/\S+|https?://redd\.it/\S+", re.IGNORECASE)


def _csv():
    return channel_dir() / "stories.csv"


def _posts():
    d = channel_dir() / "posts"
    d.mkdir(exist_ok=True)
    return d


def read() -> list[dict]:
    p = _csv()
    if not p.exists():
        return []
    return [{k: r.get(k, "") or "" for k in FIELDS} for r in csv.DictReader(open(p, encoding="utf-8-sig"))]


def write(rows: list[dict]) -> None:
    with open(_csv(), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def set_status(sid: str, status: str, note: str | None = None) -> None:
    rows = read()
    for r in rows:
        if r["id"] == sid:
            r["status"] = status
            if note is not None:
                r["note"] = note[:200]
    write(rows)


def post(sid: str) -> dict:
    return load_json(_posts() / f"{sid}.json")


# ---------- reading pasted stories ----------

def parse(chunk: str) -> dict | None:
    """One pasted story -> {id, title, text, subreddit, url}, or None if there is no story in it."""
    lines = [ln for ln in chunk.splitlines() if not ln.lstrip().startswith("#")]
    head, url, title, sub = True, "", "", ""
    body = []
    for ln in lines:
        s = ln.strip()
        if head and not s:
            continue
        if head and not url and URL.fullmatch(s):
            url = s
            continue
        if head and re.match(r"(?i)^(title|subreddit|url):", s):  # optional "title: ..." style lines
            k, v = s.split(":", 1)
            k, v = k.lower(), v.strip()
            title, sub, url = (v, sub, url) if k == "title" else (title, v, url) if k == "subreddit" else (title, sub, v)
            continue
        if head and s == "---":
            continue
        head = False
        body.append(ln.rstrip())
    text = "\n".join(body).strip()
    if not text:
        return None
    m = re.search(r"/r/([A-Za-z0-9_]+)", url)
    sub = (sub or (m.group(1) if m else "")).removeprefix("r/")
    post_id = re.search(r"/comments/([a-z0-9]+)", url)
    sid = f"rd_{post_id.group(1)}" if post_id else "in_" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    if not title:  # the link's slug, else the opening words; Claude writes the real Hindi title later
        slug = re.search(r"/comments/[a-z0-9]+/([^/?#]+)", url)
        title = slug.group(1).replace("_", " ") if slug else " ".join(text.split()[:10]) + "..."
    return {"id": sid, "title": title, "text": text, "subreddit": sub, "url": url}


def import_inbox() -> int:
    inbox = channel_dir() / "inbox"
    inbox.mkdir(exist_ok=True)
    paste = inbox / PASTE_FILE
    if not paste.exists():
        paste.write_text(PASTE_HELP, encoding="utf-8")
    rows, known = read(), {r["id"] for r in read()}
    added = 0
    for f in sorted(inbox.glob("*.txt")):
        raw = f.read_text(encoding="utf-8-sig")
        chunks = [c for c in SEPARATOR.split(raw) if c.strip()]
        found = [p for p in (parse(c) for c in chunks) if p]
        if not found:
            continue
        for p in found:
            if p["id"] in known:
                log(f"inbox: already have '{p['title'][:50]}', skipped")
                continue
            if len(p["text"]) < MIN_CHARS:
                log(f"inbox: '{p['title'][:50]}' is too short ({len(p['text'])} characters), skipped")
                continue
            save_json(_posts() / f"{p['id']}.json", p)
            rows.append({"id": p["id"], "subreddit": p["subreddit"], "title": p["title"][:150], "url": p["url"],
                         "chars": str(len(p["text"])), "added": date.today().isoformat(),
                         "status": "new", "note": ""})
            known.add(p["id"])
            added += 1
        # keep a copy of what was read, then clear the paste file / remove other files
        done = inbox / "imported"
        done.mkdir(exist_ok=True)
        (done / f"{datetime.now():%Y-%m-%d_%H%M%S}_{f.name}").write_text(raw, encoding="utf-8")
        if f.name == PASTE_FILE:
            f.write_text(PASTE_HELP, encoding="utf-8")
        else:
            f.unlink()
    write(rows)
    if added:
        log(f"inbox: added {added} stories ({len(unused(rows))} waiting)")
    return added


# ---------- picking ----------

def unused(rows=None) -> list[dict]:
    return [r for r in (rows if rows is not None else read()) if r["status"] == "new"]


def pick() -> dict | None:
    """Ask Claude to choose the best of the next few stories; unsuitable ones are marked rejected."""
    cand = unused()[:cfg()["story"].get("shortlist", 8)]  # oldest first
    if not cand:
        return None
    listing = "\n\n".join(
        f"=== id: {r['id']} | r/{r['subreddit'] or '?'}\nTitle: {r['title']}\n" + post(r["id"])["text"][:2500]
        for r in cand)
    prompt = (ROOT / "prompts" / "reddit_pick.md").read_text(encoding="utf-8").replace("{stories}", listing)
    log(f"stories: Claude is choosing from {len(cand)}")
    res = ask_json(prompt)
    ids = {r["id"] for r in cand}
    rejected = 0
    for rej in res.get("reject", []):
        if rej.get("id") in ids and rej.get("id") != res.get("pick"):
            set_status(rej["id"], "rejected", rej.get("reason", ""))
            rejected += 1
    choice = res.get("pick")
    if choice not in ids:
        log("stories: Claude found no suitable story among these")
        return pick() if rejected and unused() else None  # try the next ones only if these were rejected
    set_status(choice, "picked", res.get("why", ""))
    return next(r for r in read() if r["id"] == choice)


def in_progress() -> dict | None:
    return next((r for r in read() if r["status"] == "picked"), None)


def summary() -> str:
    counts = {}
    for r in read():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return json.dumps(counts)
