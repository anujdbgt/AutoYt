"""The topic queue (topics.csv): read, update, refill it with Claude, and group topics into collections.

A collection is a set of connected Shorts (one epic arc, one deity's family...) that can later be
joined into a long-form video. See tools/longform_report.py for the report.
"""
import csv
import re
from collections import Counter
from datetime import date, datetime, timedelta

from .claude_cli import ask_json
from .common import ROOT, cfg, log, save_json

TOPICS = ROOT / "topics.csv"
RESEARCH = ROOT / "research"
FIELDS = ["id", "series", "collection", "topic", "source", "publish_by", "status",
          "event", "event_date", "why", "visual_notes"]
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def read() -> list[dict]:
    with open(TOPICS, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in FIELDS:
            r[k] = (r.get(k) or "").strip()
    return rows


def write(rows: list[dict]) -> None:
    extra = [k for r in rows for k in r if k not in FIELDS]
    fields = FIELDS + list(dict.fromkeys(extra))
    # utf-8-sig so Excel opens the Hindi text correctly.
    with open(TOPICS, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)


def set_status(tid: str, status: str) -> None:
    rows = read()
    for r in rows:
        if r["id"] == tid:
            r["status"] = status
    write(rows)


def todo_count(rows=None) -> int:
    return sum(r["status"] == "todo" for r in (rows or read()))


def collection_summary(rows) -> str:
    counts = Counter(r["collection"] for r in rows if r["collection"])
    events = {r["collection"]: f"{r['event']} on {r['event_date']}" for r in rows if r["event"]}
    return "\n".join(f"- {name} ({n})" + (f", festival: {events[name]}" if name in events else "")
                     for name, n in counts.most_common()) or "(none yet)"


def _norm(s: str) -> str:
    return " ".join(s.lower().replace("'", "").replace("?", "").split())


def _fill(template: str, **kw) -> str:
    for k, v in kw.items():
        template = template.replace("{" + k + "}", str(v))
    return template


def refill(count: int | None = None) -> list[dict]:
    """Ask Claude for new topics and append them as 'todo'. Returns the rows added."""
    c = cfg()["topics"]
    count = count or c["batch"]
    rows = read()
    series = c.get("series") or sorted({r["series"] for r in rows})
    existing = "\n".join(f"- {r['topic']} ({r['source']})" for r in rows) or "(none yet)"
    today = date.today()
    research = ""
    if c.get("research", True):
        horizon = today + timedelta(days=c.get("horizon_days", 45))
        f = cfg().get("festivals", {})
        per = f.get("shorts_per_festival", 5)
        research = _fill((ROOT / "prompts" / "topics_research.md").read_text(encoding="utf-8"),
                         today=today.isoformat(), horizon=horizon.isoformat(),
                         per_festival=per, build_up=per - 1,
                         early_days=f.get("shorts_from_days_before", 21),
                         late_days=f.get("shorts_until_days_before", 10),
                         full_plan_days=f.get("full_plan_min_days", 16))
    prompt = _fill((ROOT / "prompts" / "topics.md").read_text(encoding="utf-8"),
                   today=today.strftime("%A %d %B %Y"), research=research,
                   series="\n".join(f"- {s}" for s in series), collections=collection_summary(rows),
                   existing=existing, guidance=(c.get("guidance") or "(none)").strip(), count=count)

    if research:
        log(f"topics: Claude is researching festivals, trends and visuals, then picking {count} topics")
        reply = ask_json(prompt, tools="WebSearch,WebFetch", timeout=1800)
        save_research(reply.get("research") or {}, today)
    else:
        log(f"topics: asking Claude for {count} new topics")
        reply = ask_json(prompt)
    new = reply.get("topics", [])

    seen = {_norm(r["topic"]) for r in rows}
    next_id = max((int(r["id"]) for r in rows if r["id"].isdigit()), default=0) + 1
    added = []
    for t in new:
        topic, source = str(t.get("topic", "")).strip(), str(t.get("source", "")).strip()
        if not topic or not source or _norm(topic) in seen:
            continue
        pub = str(t.get("publish_by") or "").strip()
        if not DATE.fullmatch(pub) or pub < today.isoformat():
            pub = ""
        ev_date = str(t.get("event_date") or "").strip()
        ev = str(t.get("event") or "").strip() if DATE.fullmatch(ev_date) else ""
        row = dict(id=str(next_id), series=t.get("series") if t.get("series") in series else series[0],
                   collection=str(t.get("collection", "")).strip(), topic=topic, source=source,
                   publish_by=pub, status="todo", event=ev, event_date=ev_date if ev else "",
                   why=str(t.get("why", "")).strip(), visual_notes=str(t.get("visual_notes", "")).strip())
        rows.append(row)
        added.append(row)
        seen.add(_norm(topic))
        next_id += 1
    write(rows)
    for r in added:
        when = f"  publish by {r['publish_by']}" if r["publish_by"] else ""
        log(f"  + {r['id']}: [{r['collection']}] {r['topic']} ({r['source']}){when}")
    return added


def save_research(res: dict, day: date) -> None:
    """Keep what Claude found, as JSON and as a readable note in research/."""
    if not res:
        return
    RESEARCH.mkdir(exist_ok=True)
    if (RESEARCH / f"{day}.json").exists():  # second refill on the same day: don't overwrite the first
        day = f"{day}_{datetime.now():%H%M}"
    save_json(RESEARCH / f"{day}.json", res)
    md = [f"# Topic research, {day}\n", "## Upcoming festivals\n"]
    md += [f"- **{f.get('name')}** ({f.get('date')}): {', '.join(f.get('stories', []))}"
           for f in res.get("festivals", [])] or ["- (none found)"]
    md += ["\n## News and events\n"]
    md += [f"- **{n.get('headline')}** ({n.get('date')}, {n.get('place_or_deity')}): {n.get('legend')}"
           + (f" [link]({n['url']})" if n.get("url") else "")
           for n in res.get("news", [])] or ["- (none found)"]
    md += ["\n## What gets views\n"] + [f"- {x}" for x in res.get("trends", [])]
    md += ["\n## Visuals that perform\n"] + [f"- {x}" for x in res.get("visual_insights", [])]
    md += ["\n## Sources\n"] + [f"- {x}" for x in res.get("sources", [])]
    (RESEARCH / f"{day}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"topics: research notes saved to research\\{day}.md")


def group() -> int:
    """Ask Claude to put every topic without a collection into one. Returns how many were assigned."""
    rows = read()
    todo = [r for r in rows if not r["collection"]]
    if not todo:
        log("topics: every topic already has a collection")
        return 0
    prompt = _fill((ROOT / "prompts" / "collections.md").read_text(encoding="utf-8"),
                   collections=collection_summary(rows),
                   topics="\n".join(f"- id {r['id']}: {r['topic']} ({r['source']})" for r in todo))
    log(f"topics: asking Claude to group {len(todo)} topics into collections")
    found = {str(a.get("id")): str(a.get("collection", "")).strip()
             for a in ask_json(prompt).get("assignments", [])}
    n = 0
    for r in todo:
        if found.get(r["id"]):
            r["collection"] = found[r["id"]]
            n += 1
    write(rows)
    return n


def refill_if_low() -> None:
    c = cfg()["topics"]
    if not c.get("auto_refill", True):
        return
    left = todo_count()
    if left >= c["min_todo"]:
        return
    log(f"topics: only {left} 'todo' topics left")
    try:
        refill()
    except Exception as e:  # never block a run that still has topics to make
        log(f"topics: refill failed ({e})")
