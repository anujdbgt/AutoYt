"""Reddit-story channels: one story -> N Shorts (भाग 1..N) + one long video, all with one voice and one art style.

    story.json   Claude's Hindi adaptation: parts (scenes), breakdown, title, tags...
    card.json    the story card: voice, art style, characters, image seed; read by every part and the long video
    voice/       one wav per scene (p1_01.wav ... b_01.wav)
    images/      one png per scene, same names
    part_1/ ...  each Short: voice.wav, timings.json, clips, captions, final_music.mp4, upload.json
    long/        the long video: same steps, then final_16x9.mp4 + thumbnail.jpg + upload.json

Like the MythShorts steps, every step skips itself when its output exists: a failed run resumes, and
deleting a file redoes that step.
"""
import json
import random
import re
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

from . import captions, images, longform, music, reddit, upload, video
from .claude_cli import ask_json
from .common import ROOT, cfg, channel_dir, duration, ffmpeg, load_json, log, save_json
from .voice import apply_pronunciation, tts

MOODS = {"eerie", "tense", "calm"}


def out_root() -> Path:
    return ROOT / "output" / cfg()["channel"]


def folder_for(sid: str) -> Path:
    existing = sorted(out_root().glob(f"*_{sid}"))
    out = existing[-1] if existing else out_root() / f"{date.today()}_{sid}"
    out.mkdir(parents=True, exist_ok=True)
    return out


def _fill(template: str, **kw) -> str:
    for k, v in kw.items():
        template = template.replace("{" + k + "}", str(v))
    return template


def _words(scenes) -> int:
    return sum(len(sc["narration"].split()) for sc in scenes)


# ---------- 1. the Hindi script ----------

def validate(s: dict) -> None:
    st = cfg()["story"]
    for k in ("title", "parts", "breakdown", "characters", "description", "tags"):
        if k not in s:
            raise ValueError(f"story JSON missing '{k}'")
    if len(s["parts"]) != st["parts"]:
        raise ValueError(f"{len(s['parts'])} parts, expected {st['parts']}")
    for n, p in enumerate(s["parts"], 1):
        if not p.get("scenes") or not all(sc.get("narration") and sc.get("image_prompt") for sc in p["scenes"]):
            raise ValueError(f"part {n}: every scene needs narration and image_prompt")
        p["hook"] = p.get("hook") or p["scenes"][0]["narration"].split("।")[0]
        lo, hi = st["part_words"]
        w = _words(p["scenes"])
        if not lo - 20 <= w <= hi + 25:
            log(f"  story warning: part {n} has {w} words (target {lo}-{hi})")
    if not s["breakdown"].get("scenes"):
        raise ValueError("breakdown needs scenes")
    s["music_mood"] = s.get("music_mood") if s.get("music_mood") in MOODS else "eerie"
    s["title"] = s["title"][:70]


def write_story(row: dict, out: Path) -> dict:
    path = out / "story.json"
    if path.exists():
        return load_json(path)
    st = cfg()["story"]
    p = reddit.post(row["id"])
    save_json(out / "source.json", p)
    prompt = _fill((ROOT / "prompts" / "reddit_story.md").read_text(encoding="utf-8"),
                   parts=st["parts"], subreddit=p.get("subreddit") or "?", title=p["title"], text=p["text"],
                   min_words=st["part_words"][0], max_words=st["part_words"][1],
                   b_min=st["breakdown_words"][0], b_max=st["breakdown_words"][1],
                   styles=", ".join(cfg()["art"]["styles"]))
    log("story: Claude is writing the Hindi parts")
    last = None
    for attempt in range(2):
        s = ask_json(prompt)
        try:
            validate(s)
            break
        except ValueError as e:
            last = e
            log(f"  story invalid ({e}), asking again")
    else:
        raise RuntimeError(f"Claude's story did not pass checks twice: {last}")
    s.update(story_id=row["id"], subreddit=p.get("subreddit", ""), url=p.get("url", ""))
    save_json(path, s)
    return s


# ---------- 2. the story card ----------

def _history_path():
    return channel_dir() / "history.json"


def make_card(s: dict, out: Path) -> dict:
    """Pick this story's voice and art style (never the last few used) and fix its characters."""
    path = out / "card.json"
    if path.exists():
        return load_json(path)
    hist = load_json(_history_path()) if _history_path().exists() else {"voices": [], "styles": []}
    v, a = cfg()["voice"], cfg()["art"]

    recent_v = set(hist["voices"][-v.get("avoid_last", 2):])
    pool = v["pool"]
    gender = s.get("narrator_gender")
    fits = [x for x in pool if gender not in ("male", "female") or x["gender"] == gender] or pool
    voice_ = random.choice([x for x in fits if x["speaker"] not in recent_v] or fits)

    recent_s = set(hist["styles"][-a.get("avoid_last", 2):])
    names = list(a["styles"])
    ranked = [n for n in s.get("style_choices", []) if n in a["styles"]] + names
    style = next((n for n in ranked if n not in recent_s), ranked[0])

    card = {"voice": {"speaker": voice_["speaker"], "pace": voice_.get("pace", v.get("pace", 1.0))},
            "style": {"name": style, "line": " ".join(a["styles"][style].split())},
            "characters": {c["id"]: c["description"] for c in s.get("characters", []) if c.get("id")},
            "setting": s.get("setting", ""), "seed": random.randint(0, 2**31)}
    save_json(path, card)
    hist["voices"] = (hist["voices"] + [card["voice"]["speaker"]])[-30:]
    hist["styles"] = (hist["styles"] + [style])[-30:]
    save_json(_history_path(), hist)
    log(f"card: voice {card['voice']['speaker']}, style {style}")
    return card


# ---------- 3. scenes, voice, images ----------

def all_scenes(s: dict) -> list[dict]:
    """Every scene once, with a key used for its voice and image files."""
    out = []
    for n, p in enumerate(s["parts"], 1):
        for i, sc in enumerate(p["scenes"], 1):
            out.append({**sc, "key": f"p{n}_{i:02}", "part": n})
    for i, sc in enumerate(s["breakdown"]["scenes"], 1):
        out.append({**sc, "key": f"b_{i:02}", "part": 0})
    return out


def make_voice(s: dict, card: dict, out: Path) -> None:
    vdir = out / "voice"
    vdir.mkdir(exist_ok=True)
    scenes = all_scenes(s)
    for k, sc in enumerate(scenes, 1):
        wav = vdir / f"{sc['key']}.wav"
        if not wav.exists():
            log(f"voice: {k}/{len(scenes)} ({card['voice']['speaker']})")
            tts(apply_pronunciation(sc["narration"]), wav, speaker=card["voice"]["speaker"],
                pace=card["voice"]["pace"])


def image_prompt(sc: dict, card: dict) -> str:
    text = sc["image_prompt"]
    for cid, desc in sorted(card["characters"].items(), key=lambda x: -len(x[0])):
        text = re.sub(rf"\b{re.escape(cid)}\b", f"({desc})", text)
    return ", ".join(x for x in [card["style"]["line"], text, card.get("setting", "")] if x)


def make_images(s: dict, card: dict, out: Path) -> None:
    idir = out / "images"
    idir.mkdir(exist_ok=True)
    todo = [(k, sc) for k, sc in enumerate(all_scenes(s)) if not (idir / f"{sc['key']}.png").exists()]
    if todo:
        images.wait_for_comfy()
    for k, sc in todo:
        log(f"images: {sc['key']}")
        images.render(image_prompt(sc, card), idir / f"{sc['key']}.png", seed=card["seed"] + k)


# ---------- 4. the videos ----------

def attribution(s: dict) -> str:
    sub = f" (r/{s['subreddit']})" if s.get("subreddit") else ""
    return f"यह कहानी Reddit{sub} पर साझा किए गए एक असली अनुभव पर आधारित है, जिसे हिंदी में दोबारा लिखा गया है।"


def render(s: dict, out: Path, name: str, scenes: list[dict], idx: int, hook: str,
           part_label="", end_line="") -> Path:
    """Build one vertical video in out/<name>/ from the story's scene voices and images,
    using the MythShorts video, caption and music steps."""
    d = out / name
    d.mkdir(exist_ok=True)
    if (d / "final_music.mp4").exists():
        return d / "final_music.mp4"
    v = cfg()["voice"]
    pdir = d / "voice"
    pdir.mkdir(exist_ok=True)
    rows, t = [], 0.0
    for i, sc in enumerate(scenes, 1):
        raw, padded = out / "voice" / f"{sc['key']}.wav", pdir / f"{i:02}.wav"
        pad = v["pause"] + (v["end_pause"] if i == len(scenes) else 0)
        if not padded.exists():
            ffmpeg(["-i", raw, "-af", f"apad=pad_dur={pad}", "-ar", v["sample_rate"], "-ac", "1",
                    "-c:a", "pcm_s16le", padded])
        speech, total = duration(raw), duration(padded)
        rows.append({"scene": i, "start": round(t, 3), "end": round(t + total, 3),
                     "duration": round(total, 3), "speech": round(speech, 3)})
        t += total
    if not (d / "voice.wav").exists():
        (pdir / "list.txt").write_text("".join(f"file '{i:02}.wav'\n" for i in range(1, len(scenes) + 1)),
                                       encoding="utf-8")
        ffmpeg(["-f", "concat", "-safe", "0", "-i", pdir / "list.txt", "-c:a", "pcm_s16le", d / "voice.wav"])
    save_json(d / "timings.json", {"scenes": rows, "total": round(t, 3)})
    log(f"render: {name} ({t:.0f}s)")

    sv = {"hook": hook, "scenes": [{"narration": sc["narration"]} for sc in scenes],
          "source_line": end_line, "part_label": part_label, "music_mood": s["music_mood"], "topic_id": idx}
    imgs = [out / "images" / f"{sc['key']}.png" for sc in scenes]
    raw_v = video.make(sv, d / "voice.wav", imgs, d)
    f = captions.make(sv, raw_v, d)
    return music.make(sv, f, d)


def part_scenes(s: dict, n: int) -> list[dict]:
    return [sc for sc in all_scenes(s) if sc["part"] == n]


def long_scenes(s: dict) -> list[dict]:
    return [sc for sc in all_scenes(s) if not sc.get("short_only")]


def make_videos(s: dict, out: Path) -> dict:
    n_parts = len(s["parts"])
    files = {}
    for n in range(1, n_parts + 1):
        end = f"भाग {n + 1} चैनल पर देखिए" if n < n_parts else "पूरी कहानी और उसका सच: चैनल पर"
        files[f"part_{n}"] = render(s, out, f"part_{n}", part_scenes(s, n), n, s["parts"][n - 1]["hook"],
                                    part_label=f"भाग {n}/{n_parts}", end_line=end)
    files["long"] = render(s, out, "long", long_scenes(s), 0, s["parts"][0]["hook"])
    files["long_16x9"] = to_landscape(out / "long")
    files["thumbnail"] = thumbnail(s, out)
    return files


def to_landscape(d: Path) -> Path:
    """The vertical long video (with its captions) framed in 16:9 over a blurred copy of itself."""
    final = d / "final_16x9.mp4"
    if not final.exists():
        log("render: long video to 16:9")
        graph = f"{longform._frame('0:v')},format=yuv420p[v];[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a]"
        ffmpeg(["-i", "final_music.mp4", "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
                *longform._venc(), final.name], cwd=d)
    return final


def thumbnail(s: dict, out: Path) -> Path:
    d = out / "long"
    thumb = d / "thumbnail.jpg"
    if thumb.exists():
        return thumb
    import os
    fonts = os.path.relpath(ROOT / "fonts", d).replace("\\", "/")
    text = longform._esc(s.get("thumbnail_text") or s["title"])
    (d / "thumb.ass").write_text(longform._head(1280, 720) + longform._dl(0, 5, "Thumb", text), encoding="utf-8-sig")
    img = out / "images" / "p1_01.png"
    graph = ("[0:v]split[a][b];[a]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
             "boxblur=30:3,eq=brightness=-0.25[bg];[b]scale=-2:720,eq=saturation=1.1[fg];"
             f"[bg][fg]overlay=W-w-50:0,ass=thumb.ass:fontsdir={fonts}[v]")
    ffmpeg(["-i", img, "-filter_complex", graph, "-map", "[v]", "-frames:v", "1", "-q:v", "2", thumb.name], cwd=d)
    return thumb


def chapters(s: dict, out: Path) -> list[tuple[float, str]]:
    tim = load_json(out / "long" / "timings.json")["scenes"]
    marks, seen = [], set()
    for sc, t in zip(long_scenes(s), tim):
        label = f"भाग {sc['part']}" if sc["part"] else "सच या भ्रम?"
        if label not in seen:
            seen.add(label)
            marks.append((0.0 if not marks else t["start"], label))
    return marks


# ---------- 5. upload and posting plan ----------

def _schedule_path():
    return channel_dir() / "schedule.json"


def next_dates(n: int) -> list[str]:
    """n posting days after the last planned one (one part per day, starting tomorrow at the earliest)."""
    p = _schedule_path()
    last = date.fromisoformat(load_json(p)["last_date"]) if p.exists() else date.today()
    start = max(last + timedelta(days=1), date.today() + timedelta(days=1))
    days = [(start + timedelta(days=i)).isoformat() for i in range(n)]
    save_json(p, {"last_date": days[-1]})
    return days


def days_queued() -> int:
    p = _schedule_path()
    if not p.exists():
        return 0
    return (date.fromisoformat(load_json(p)["last_date"]) - date.today()).days


def _publish_at(day: str) -> str | None:
    y = cfg()["youtube"]
    if not y.get("schedule"):
        return None
    hh, mm = (int(x) for x in y.get("publish_time", "19:00").split(":"))
    return datetime.fromisoformat(day).replace(hour=hh, minute=mm).astimezone().isoformat()


def _tags(s: dict) -> list[str]:
    return upload.build_tags(s.get("tags", []), [], [])


def do_upload(s: dict, out: Path, files: dict) -> dict:
    p = out / "upload.json"
    plan = load_json(p) if p.exists() else {}
    n_parts = len(s["parts"])
    if "dates" not in plan:
        plan["dates"] = next_dates(n_parts)
        save_json(p, plan)
    ch = upload.channel()
    plan.setdefault("channel", ch["title"])
    tags = _tags(s)
    hashtags = " ".join(upload.build_hashtags(s.get("hashtags", []), []))

    if "long" not in plan:
        log(f"upload: long video to '{ch['title']}' as private")
        chap = "\n".join(f"{longform._fmt_time(t)} {c}" for t, c in chapters(s, out))
        desc = "\n\n".join([upload.strip_hashtags(s["description"]), "अध्याय:\n" + chap, attribution(s),
                            " ".join(upload.build_hashtags(s.get("hashtags", []), [], shorts=False))])
        vid = upload.upload(files["long_16x9"], {"title": f"{s['title']} | पूरी कहानी", "tags": tags,
                                                 "final_tags": True}, desc=desc,
                            publish_at=_publish_at(plan["dates"][0]))
        plan["long"] = {"id": vid, "url": f"https://youtube.com/watch?v={vid}", "date": plan["dates"][0],
                        "studio": f"https://studio.youtube.com/video/{vid}/edit",
                        "thumbnail_set": upload.set_thumbnail(vid, files["thumbnail"])}
        save_json(p, plan)

    for n in range(1, n_parts + 1):
        key = f"part_{n}"
        if key in plan:
            continue
        log(f"upload: भाग {n}")
        part = s["parts"][n - 1]
        desc = "\n\n".join([part["hook"], upload.strip_hashtags(s["description"]),
                            f"भाग {n}/{n_parts}. पूरी कहानी एक वीडियो में: {plan['long']['url']}",
                            attribution(s), hashtags])
        vid = upload.upload(files[key], {"title": f"{s['title']} | भाग {n}", "tags": tags, "final_tags": True},
                            desc=desc, publish_at=_publish_at(plan["dates"][n - 1]))
        plan[key] = {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "date": plan["dates"][n - 1],
                     "studio": f"https://studio.youtube.com/video/{vid}/edit"}
        save_json(p, plan)
    return plan


def report(s: dict, plan: dict, out: Path) -> str:
    mode = "goes public automatically" if cfg()["youtube"].get("schedule") else "publish it yourself"
    lines = [f"Posting plan for '{s['title']}' ({mode}):",
             f"  {plan['long']['date']}  long video  {plan['long']['studio']}"]
    for n in range(1, len(s["parts"]) + 1):
        u = plan[f"part_{n}"]
        lines.append(f"  {u['date']}  भाग {n}       {u['studio']}")
    lines.append("In Studio, set each Short's 'Related video' to the long video (the API can't do this).")
    if not plan["long"].get("thumbnail_set"):
        lines.append(f"Upload the thumbnail by hand: {out / 'long' / 'thumbnail.jpg'}")
    return "\n".join(lines)


# ---------- orchestration ----------

def make_story(row: dict, no_upload: bool) -> int:
    out = folder_for(row["id"])
    log(f"=== Story {row['id']}: {row['title'][:70]} -> {out.relative_to(ROOT)}")
    try:
        s = write_story(row, out)
        card = make_card(s, out)
        make_voice(s, card, out)
        make_images(s, card, out)
        files = make_videos(s, out)
        if no_upload:
            log(f"Finished without upload: {out}")
            return 0
        plan = do_upload(s, out, files)
        reddit.set_status(row["id"], "done")
        log("=== Done.\n" + report(s, plan, out))
        return 0
    except Exception:
        log("FAILED:\n" + traceback.format_exc())
        log("Fix the problem and run again; finished steps are skipped.")
        return 1


def main(args) -> int:
    if args.signin:
        ch = upload.channel()
        log(f"Signed in to YouTube channel '{ch['title']}' for {cfg()['channel']}")
        return 0
    reddit.import_inbox()
    if args.story:
        row = next((r for r in reddit.read() if r["id"] == args.story), None)
        if not row:
            log(f"No story {args.story} in {channel_dir() / 'stories.csv'}")
            return 1
        reddit.set_status(row["id"], "picked")
        return make_story(row, args.no_upload)

    count = args.count
    if not count:
        queued = days_queued()
        buffer = cfg().get("daily", {}).get("buffer_days", 3)
        if queued >= buffer and not reddit.in_progress():
            log(f"{queued} days of parts are already planned (buffer {buffer}); nothing to make today.")
            return 0
        count = 1
    result, made = 0, set()
    for i in range(count):
        row = reddit.in_progress()  # finish an interrupted story first
        if row and row["id"] in made:  # made this run without upload: move on to a new one
            row = None
        if not row:
            row = reddit.pick()
        if not row:
            log(f"No story to make. Paste stories into {channel_dir() / 'inbox' / reddit.PASTE_FILE}")
            return 1
        made.add(row["id"])
        result = make_story(row, args.no_upload)
        if result:
            break
    return result
