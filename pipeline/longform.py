"""Long-form videos: join a collection's finished Shorts into one 16:9 video with chapters, then upload it.

Layout: intro (title + Claude-written narration) -> for each Short: chapter card + the Short's
voiced video framed in 16:9 over a blurred copy of itself, with captions -> outro. Music under all.
Output in output/longform/<collection-slug>/. Like the Shorts, every step skips itself if its file
exists, so a failed build resumes; delete a file to redo that step.
"""
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import music, topics, upload
from .captions import chunks, ts
from .claude_cli import ask_json
from .common import ROOT, cfg, duration, ffmpeg, load_json, log, save_json
from .voice import apply_pronunciation, tts

LONG = ROOT / "output" / "longform"
W, H, FPS = 1920, 1080, 30
FONTS = "../../../fonts"  # relative to output/longform/<slug>/

ASS_HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},76,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,0,2,80,80,55,1
Style: Card,{font},124,&H0000D7FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,0,5,120,120,0,1
Style: Title,{font},76,&H0000D7FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,0,8,100,100,70,1
Style: Src,{font},36,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,0,3,60,60,40,1
Style: Thumb,{font},112,&H0000D7FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,4,60,520,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


# ---------- helpers ----------

def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "collection"


def folder(name: str) -> Path:
    return LONG / slug(name)


def built(name: str) -> bool:
    return (folder(name) / "upload.json").exists()


def short_folder(tid: str) -> Path | None:
    for f in sorted((ROOT / "output").glob(f"*_{tid}"), reverse=True):
        if (f / "video_raw.mp4").exists() and (f / "script.json").exists() and (f / "timings.json").exists():
            return f
    return None


def _esc(text: str) -> str:
    return str(text).replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def _dl(start, end, style, text_raw) -> str:
    return f"Dialogue: 0,{ts(start)},{ts(end)},{style},,0,0,0,,{text_raw}\n"


def _head(w=W, h=H) -> str:
    return ASS_HEAD.format(W=w, H=h, font=cfg()["captions"]["font"])


def _venc() -> list:
    lf = cfg()["longform"]
    if lf.get("encoder") == "h264_nvenc":
        v = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(lf["crf"]), "-b:v", "0"]
    else:
        v = ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(lf["crf"])]
    # identical settings for every segment, so they can be joined without re-encoding
    return v + ["-pix_fmt", "yuv420p", "-r", str(FPS), "-video_track_timescale", "30000",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k"]


def _frame(src: str, with_fg=True) -> str:
    """16:9 frame: blurred, darkened fill plus the portrait picture centred on top."""
    bg = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"boxblur=40:4,eq=brightness=-0.12")
    if not with_fg:
        return f"[{src}]{bg}"
    return f"[{src}]split[a][b];[a]{bg}[bg];[b]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0"


def _fmt_time(sec: float) -> str:
    s = int(sec)
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


# ---------- which collections are due ----------

def due(rows=None) -> list[str]:
    """Collections that should get a long-form now, most urgent first."""
    rows = rows or topics.read()
    lf = cfg()["longform"]
    today = date.today()
    by = defaultdict(list)
    for r in rows:
        if r["collection"]:
            by[r["collection"]].append(r)
    out = []
    for name, rs in by.items():
        if built(name):
            continue
        done = [r for r in rs if r["status"] == "done" and short_folder(r["id"])]
        events = sorted(r["event_date"] for r in rs if r["event_date"])
        if events:
            ev = date.fromisoformat(events[-1])
            if ev < today:
                continue  # festival passed
            target = ev - timedelta(days=lf["festival_days_before"])
            finished = all(r["status"] in ("done", "needs_review") for r in rs)
            if len(done) >= lf["festival_min_shorts"] and (
                    finished or today >= target - timedelta(days=lf["build_days_early"])):
                out.append((target, name))
        elif len(done) >= lf["min_shorts"]:
            out.append((date.max, name))
    return [n for _, n in sorted(out)]


# ---------- build ----------

def _shorts_for(name: str, ids=None) -> list[dict]:
    rows = topics.read()
    pick = [r for r in rows if r["id"] in ids] if ids else \
        [r for r in rows if r["collection"] == name and r["status"] == "done"]
    shorts = []
    for r in pick:
        f = short_folder(r["id"])
        if f:
            shorts.append({"id": r["id"], "row": r, "dir": f, "s": load_json(f / "script.json"),
                           "t": load_json(f / "timings.json")})
    return shorts


def _plan(name, shorts, out) -> dict:
    p = out / "plan.json"
    if p.exists():
        return load_json(p)
    ev = next((s["row"] for s in shorts if s["row"]["event"]), None)
    event = f"Festival: {ev['event']} on {ev['event_date']}" if ev else "No festival (evergreen collection)."
    listing = "\n\n".join(
        f"id {s['id']}: {s['s']['title']} ({s['s'].get('source_line', '')})\n"
        + " ".join(sc["narration"] for sc in s["s"]["scenes"]) for s in shorts)
    prompt = (ROOT / "prompts" / "longform.md").read_text(encoding="utf-8")
    for k, v in {"collection": name, "event": event, "shorts": listing}.items():
        prompt = prompt.replace("{" + k + "}", v)
    log(f"longform: Claude is planning '{name}' ({len(shorts)} Shorts)")
    plan = ask_json(prompt)
    ids = [s["id"] for s in shorts]
    order = [str(i) for i in plan.get("order", []) if str(i) in ids]
    plan["order"] = list(dict.fromkeys(order + ids))  # every Short exactly once
    plan["chapters"] = {i: plan.get("chapters", {}).get(i) or next(
        s["s"]["title"] for s in shorts if s["id"] == i) for i in plan["order"]}
    plan["event"] = ev["event"] if ev else ""
    plan["event_date"] = ev["event_date"] if ev else ""
    save_json(p, plan)
    return plan


def _voice(text, path):
    if not path.exists():
        tts(apply_pronunciation(text), path)
    return duration(path)


def _still_segment(out, name, image, audio, seconds, ass_lines):
    seg = out / f"{name}.mp4"
    if seg.exists():
        return seg
    (out / f"{name}.ass").write_text(_head() + "".join(ass_lines), encoding="utf-8-sig")
    audio_in = ["-i", audio] if audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    fg = name != "card" and not name.startswith("card")
    graph = (f"{_frame('0:v', with_fg=fg)},ass={name}.ass:fontsdir={FONTS},format=yuv420p[v];"
             f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad[a]")
    ffmpeg(["-loop", "1", "-framerate", FPS, "-i", image, *audio_in, "-filter_complex", graph,
            "-map", "[v]", "-map", "[a]", "-t", f"{seconds:.3f}", *_venc(), seg.name], cwd=out)
    return seg


def _body_segment(out, n, sh):
    seg = out / f"body_{n:02}.mp4"
    if seg.exists():
        return seg
    c = cfg()["captions"]
    lines = []
    for sc, t in zip(sh["s"]["scenes"], sh["t"]["scenes"]):
        parts = chunks(sc["narration"], c["words_per_chunk"] + 1)
        weights = [max(len(p), 1) for p in parts]
        pos = t["start"]
        for p, w in zip(parts, weights):
            d = t["speech"] * w / sum(weights)
            lines.append(_dl(pos, pos + d, "Cap", _esc(p)))
            pos += d
    total = sh["t"]["total"]
    if sh["s"].get("source_line"):
        lines.append(_dl(max(total - 4, 0), total, "Src", _esc(sh["s"]["source_line"])))
    (out / f"body_{n:02}.ass").write_text(_head() + "".join(lines), encoding="utf-8-sig")
    graph = (f"{_frame('0:v')},ass=body_{n:02}.ass:fontsdir={FONTS},format=yuv420p[v];"
             f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a]")
    ffmpeg(["-i", sh["dir"] / "video_raw.mp4", "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
            *_venc(), seg.name], cwd=out)
    return seg


def _thumbnail(out, plan, shorts):
    thumb = out / "thumbnail.jpg"
    if thumb.exists():
        return thumb
    t = plan.get("thumbnail") or {}
    sh = next((s for s in shorts if s["id"] == str(t.get("short_id"))), shorts[0])
    img = sh["dir"] / "images" / f"{int(t.get('scene') or 1):02}.png"
    if not img.exists():
        img = sh["dir"] / "images" / "01.png"
    (out / "thumb.ass").write_text(
        _head(1280, 720) + _dl(0, 5, "Thumb", _esc(t.get("text") or plan["title"])), encoding="utf-8-sig")
    # 1280x720: blurred fill, the full portrait picture on the right, text on the left (never over a face).
    graph = ("[0:v]split[a][b];[a]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
             "boxblur=30:3,eq=brightness=-0.18[bg];[b]scale=-2:720,eq=saturation=1.15[fg];"
             f"[bg][fg]overlay=W-w-50:0,ass=thumb.ass:fontsdir={FONTS}[v]")
    ffmpeg(["-i", img, "-filter_complex", graph, "-map", "[v]", "-frames:v", "1", "-q:v", "2", thumb.name],
           cwd=out)
    return thumb


def build(name: str, do_upload=True, ids=None) -> Path:
    shorts = _shorts_for(name, ids)
    if len(shorts) < 2:
        raise RuntimeError(f"'{name}': need at least 2 finished Shorts, found {len(shorts)}")
    out = folder(name)
    out.mkdir(parents=True, exist_ok=True)
    plan = _plan(name, shorts, out)
    by_id = {s["id"]: s for s in shorts}
    ordered = [by_id[i] for i in plan["order"]]

    # intro and outro narration
    intro_d = _voice(plan["intro"], out / "intro.wav")
    outro_d = _voice(plan["outro"], out / "outro.wav")
    first_img = ordered[0]["dir"] / "images" / "01.png"
    last_imgs = sorted((ordered[-1]["dir"] / "images").glob("*.png"))

    log("longform: rendering segments")
    segs, chapters, t = [], [], 0.0
    intro_len = max(10.5, intro_d + 1.0)  # YouTube chapters must be at least 10 s
    segs.append(_still_segment(out, "intro", first_img, "intro.wav", intro_len,
                               [_dl(0.3, intro_len, "Title", _esc(plan["title"]))]))
    chapters.append((0.0, "परिचय"))
    t += intro_len
    for n, sh in enumerate(ordered, 1):
        title = plan["chapters"][sh["id"]]
        card = _still_segment(out, f"card_{n:02}", sh["dir"] / "images" / "01.png", None, 2.5,
                              [_dl(0, 2.5, "Card", f"{{\\fs64\\c&HFFFFFF&}}भाग {n}\\N{{\\r}}{_esc(title)}")])
        body = _body_segment(out, n, sh)
        chapters.append((t, title))
        segs += [card, body]
        t += duration(card) + duration(body)
    segs.append(_still_segment(out, "outro", last_imgs[-1], "outro.wav", outro_d + 1.5, []))

    final = out / "final.mp4"
    if not final.exists():
        (out / "segments.txt").write_text("".join(f"file '{s.name}'\n" for s in segs), encoding="utf-8")
        ffmpeg(["-f", "concat", "-safe", "0", "-i", "segments.txt", "-c", "copy", "joined.mp4"], cwd=out)
        mood = Counter(s["s"].get("music_mood", "calm") for s in shorts).most_common(1)[0][0]
        track = music.pick(mood)
        if track:
            D = duration(out / "joined.mp4")
            vol = cfg()["longform"]["music_volume"]
            log(f"longform: music {track}")
            ffmpeg(["-i", "joined.mp4", "-stream_loop", "-1", "-i", ROOT / "music" / track, "-filter_complex",
                    f"[1:a]volume={vol},afade=t=out:st={max(D - 3, 0):.2f}:d=3[m];"
                    f"[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "final.mp4"],
                   cwd=out)
        else:
            (out / "joined.mp4").rename(final)
    save_json(out / "chapters.json", [{"start": round(s, 2), "title": c} for s, c in chapters])
    thumb = _thumbnail(out, plan, ordered)
    log(f"longform: built {final} ({duration(final) / 60:.1f} min)")

    if do_upload:
        _upload(out, plan, ordered, chapters, final, thumb)
    return out


def description(plan, shorts, chapters) -> str:
    names = [n for s in shorts for n in s["s"].get("names_used", [])]
    tags = upload.build_hashtags(plan.get("hashtags", []), names + plan.get("tags", []), shorts=False)
    chap = "\n".join(f"{_fmt_time(s)} {c}" for s, c in chapters)
    sources = "\n".join(dict.fromkeys(s["s"]["source_line"] for s in shorts if s["s"].get("source_line")))
    return "\n\n".join([upload.strip_hashtags(plan["description"]), "अध्याय:\n" + chap, sources, " ".join(tags)])


def _upload(out, plan, shorts, chapters, final, thumb):
    p = out / "upload.json"
    if p.exists():
        return load_json(p)["id"]
    ch = upload.channel()
    log(f"longform: uploading to '{ch['title']}' as private")
    names = [n for s in shorts for n in s["s"].get("names_used", [])]
    tags = upload.build_tags(plan.get("tags", []), names, [shorts[0]["row"].get("collection", ""),
                                                          shorts[0]["row"].get("event", "")])
    vid = upload.upload(final, {"title": plan["title"], "tags": tags, "final_tags": True},
                        desc=description(plan, shorts, chapters))
    thumb_ok = upload.set_thumbnail(vid, thumb)
    pub = ""
    if plan.get("event_date"):
        pub = (date.fromisoformat(plan["event_date"])
               - timedelta(days=cfg()["longform"]["festival_days_before"])).isoformat()
    save_json(p, {"id": vid, "channel": ch["title"], "channel_id": ch["id"], "publish_by": pub,
                  "thumbnail_set": thumb_ok, "shorts": [s["id"] for s in shorts],
                  "url": f"https://youtube.com/watch?v={vid}",
                  "studio": f"https://studio.youtube.com/video/{vid}/edit"})
    log("longform: uploaded\n" + upload.links(out))
    return vid


def run_due(do_upload=True) -> None:
    """Build (and upload) the most urgent due long-form, if any. Never raises."""
    try:
        names = due()
        if not names:
            return
        log(f"longform: due now: {', '.join(names)}")
        build(names[0], do_upload)
    except Exception as e:
        import traceback
        log("longform: FAILED (Shorts are unaffected; rerun to resume):\n" + traceback.format_exc())
