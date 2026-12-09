"""Step 6: script-timed Hindi captions as ASS, burned in with FFmpeg.

The hook is a big title in the upper third while it is spoken; after that, big captions of a few words
sit in the lower middle. In both, the word being spoken is highlighted.
"""
import os
import re

from .common import ROOT, cfg, ffmpeg, log, video_encoder_args
from .voice import timings

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{cap},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap_ol},4,2,70,70,{cap_v},1
Style: Hook,{font},{hook},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{hook_ol},5,8,70,70,{hook_v},1
Style: Src,{font},48,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,0,8,60,60,260,1
Style: Tag,{font},56,&H0000D7FF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,10,0,7,60,60,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(s: float) -> str:  # seconds -> h:mm:ss.cc
    cs = int(round(max(s, 0) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def clean(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def line(start, end, text, style="Cap") -> str:
    return f"Dialogue: 0,{ts(start)},{ts(end)},{style},,0,0,0,,{text}\n"


def ass_colour(hex_rgb: str) -> str:
    """'#FFD700' -> ASS '&H00D7FF&' (ASS is blue-green-red)."""
    h = hex_rgb.lstrip("#")
    return f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def chunks(narration: str, n: int) -> list[str]:
    words = narration.split()
    return [" ".join(words[i:i + n]) for i in range(0, len(words), n)]


def _norm(t: str) -> str:
    return re.sub(r"[\s\W_]+", "", t)


def word_times(words: list[str], start: float, span: float) -> list[tuple[float, float]]:
    """Spread the scene's speech time over its words by length (longer words take longer to say)."""
    weights = [len(w) + 2 for w in words]  # +2: the short pause between words
    total, pos, out = sum(weights) or 1, start, []
    for w in weights:
        d = span * w / total
        out.append((pos, pos + d))
        pos += d
    return out


def highlighted(group: list[str], i: int, colour: str) -> str:
    """The group's text with word i in the highlight colour."""
    return " ".join(f"{{\\c{colour}}}{clean(w)}{{\\c&HFFFFFF&}}" if j == i else clean(w)
                    for j, w in enumerate(group))


def karaoke(group, times, style, colour, hold_until=None) -> str:
    """One event per word: the whole group stays on screen, the spoken word lights up."""
    out = ""
    for i, (a, b) in enumerate(times):
        end = times[i + 1][0] if i + 1 < len(times) else max(b, hold_until or b)
        out += line(a, end, highlighted(group, i, colour), style)
    return out


def hook_word_count(s: dict) -> int:
    """How many of scene 1's first words are the hook (0 if scene 1 doesn't start with it)."""
    hook, words = s.get("hook", ""), s["scenes"][0]["narration"].split()
    if not hook or not _norm(" ".join(words)).startswith(_norm(hook)):
        return 0
    for n in range(1, len(words) + 1):
        if len(_norm(" ".join(words[:n]))) >= len(_norm(hook)):
            return n
    return 0


def build_ass(s: dict, tim: dict) -> str:
    v, c = cfg()["video"], cfg()["captions"]
    cap, hook = c.get("font_size", 120), c.get("hook_font_size", 104)
    out = HEADER.format(W=v["width"], H=v["height"], font=c["font"], cap=cap, hook=hook,
                        cap_ol=max(4, cap // 14), hook_ol=max(4, hook // 13),
                        cap_v=c.get("margin_bottom", 600), hook_v=c.get("hook_margin_top", 300))
    colour = ass_colour(c.get("highlight", "#FFD700"))
    n_words = c["words_per_chunk"]
    total = tim["total"]
    n_hook = hook_word_count(s)
    if not n_hook:  # older scripts: show the hook as a title on top of the normal captions
        out += line(0, c["hook_seconds"], f"{{\\c{colour}}}{clean(s['hook'])}", "Hook")
    for k, (sc, t) in enumerate(zip(s["scenes"], tim["scenes"])):
        words = sc["narration"].split()
        times = word_times(words, t["start"], t["speech"])
        if k == 0 and n_hook:
            # The hook: one big title, each word lit as it is spoken, held for at least hook_seconds.
            hold = max(times[n_hook - 1][1], c["hook_seconds"])
            if n_hook == len(words):
                hold = max(hold, t["end"])
            out += karaoke(words[:n_hook], times[:n_hook], "Hook", colour, hold)
            words, times = words[n_hook:], times[n_hook:]
        for i in range(0, len(words), n_words):
            group, gt = words[i:i + n_words], times[i:i + n_words]
            out += karaoke(group, gt, "Cap", colour)
    if s.get("part_label"):  # e.g. "भाग 2/4", top left for the whole video
        out += line(0, total, clean(s["part_label"]), "Tag")
    if s.get("source_line"):
        out += line(max(total - c["source_seconds"], 0), total, clean(s["source_line"]), "Src")
    return out


def make(s: dict, video, out):
    final = out / "final.mp4"
    if final.exists():
        return final
    (out / "captions.ass").write_text(build_ass(s, timings(out)), encoding="utf-8-sig")
    log("captions: burning in")
    # Run inside the Short's folder so the filter paths have no drive letter (C:) to escape.
    fonts = os.path.relpath(ROOT / "fonts", out).replace("\\", "/")  # no drive letter: ../../fonts
    ffmpeg(["-i", "video_raw.mp4", "-vf", f"ass=captions.ass:fontsdir={fonts}",
            *video_encoder_args(), "-c:a", "copy", "final.mp4"], cwd=out)
    return final
