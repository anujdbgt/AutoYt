"""Step 2: write the script with Claude, then fact-check it against the named source."""
import json

from .claude_cli import ask_json
from .common import ROOT, cfg, load_json, log, save_json

REQUIRED = ["title", "hook", "scenes", "source_line", "description", "tags", "names_used"]
MOODS = {"calm", "dramatic", "uplifting"}


class NeedsReview(Exception):
    """The script did not pass fact-checking within script.factcheck_rounds; a human must look at it."""


def _fill(template: str, **kw) -> str:
    # str.replace, not str.format: the prompts contain literal JSON braces.
    for k, v in kw.items():
        template = template.replace("{" + k + "}", str(v))
    return template


def validate(s: dict) -> list[str]:
    missing = [k for k in REQUIRED if k not in s]
    if missing:
        raise ValueError(f"script JSON missing keys: {missing}")
    if not s["scenes"] or not all(sc.get("narration") and sc.get("image_prompt") for sc in s["scenes"]):
        raise ValueError("every scene needs narration and image_prompt")
    if s.get("music_mood") not in MOODS:
        s["music_mood"] = "calm"
    warnings = []
    c = cfg()["script"]
    words = sum(len(sc["narration"].split()) for sc in s["scenes"])
    if not c["min_words"] - 15 <= words <= c["max_words"] + 15:
        warnings.append(f"{words} words (target {c['min_words']}-{c['max_words']})")
    if not 6 <= len(s["scenes"]) <= 8:
        warnings.append(f"{len(s['scenes'])} scenes (target 6-8)")
    if len(s["title"]) > 100:
        s["title"] = s["title"][:100]
        warnings.append("title cut to 100 characters")
    for w in warnings:
        log(f"  script warning: {w}")
    return warnings


def make(topic: dict, out):
    path = out / "script.json"
    if path.exists():
        return load_json(path)

    c = cfg()["script"]
    common = dict(topic=topic["topic"], series=topic["series"], source=topic["source"],
                  why=topic.get("why") or "(none)", visual_notes=topic.get("visual_notes") or "(none)",
                  min_words=c["min_words"], max_words=c["max_words"])

    review = out / "script_needs_review.json"
    if review.exists():
        # A rerun of a needs_review topic: keep the fixes already made (and any hand edits) and re-check them.
        log("script: resuming from script_needs_review.json")
        s = load_json(review)
        validate(s)
    else:
        log("script: writing with Claude")
        prompt = _fill((ROOT / "prompts" / "script.md").read_text(encoding="utf-8"), **common)
        s = ask_json(prompt)
        validate(s)
        save_json(out / "script_draft.json", s)

    fc_template = (ROOT / "prompts" / "factcheck.md").read_text(encoding="utf-8")
    rounds = max(2, int(c.get("factcheck_rounds", 3)))
    fc_path = out / "factcheck.json"
    history = load_json(fc_path) if review.exists() and fc_path.exists() else []  # keep earlier rounds on a resume
    for attempt in range(1, rounds + 1):
        log(f"script: fact check, attempt {attempt}")
        r = ask_json(_fill(fc_template, script=json.dumps(s, ensure_ascii=False, indent=1), **common),
                     tools="WebSearch,WebFetch")
        history.append(r)
        save_json(out / "factcheck.json", history)
        if r.get("verdict") == "pass":
            break
        log(f"  issues: {r.get('issues')}")
        if isinstance(r.get("fixed_script"), dict):
            fixed = r["fixed_script"]
            for k in ("tags", "hashtags", "names_used", "music_mood"):  # the fixer sometimes drops these
                if not fixed.get(k) and s.get(k):
                    fixed[k] = s[k]
            s = fixed
            validate(s)
    else:
        save_json(out / "script_needs_review.json", s)
        raise NeedsReview(f"fact check did not pass after {rounds} rounds; see {out / 'factcheck.json'}")

    if review.exists():
        review.rename(out / f"script_reviewed_{len(list(out.glob('script_reviewed_*.json'))) + 1}.json")
    s.update(topic_id=topic["id"], series=topic["series"], topic=topic["topic"], source=topic["source"],
             collection=topic.get("collection", ""), publish_by=topic.get("publish_by", ""))
    save_json(path, s)
    return s
