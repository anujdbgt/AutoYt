"""Step 4.3: render the same scenes in several styles so you can pick one per series.

    python tools\\style_test.py output\\2026-11-12_1
    python tools\\style_test.py output\\sach_ya_bhram\\<story> --channel sach_ya_bhram   # its art styles

Writes output\\<short>\\style_test\\<style>_<scene>.png. Put the winner in config.yaml under styles.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.common import cfg, load_json, log, set_channel  # noqa: E402
from pipeline.images import full_prompt, render, wait_for_comfy  # noqa: E402

STYLES = {
    "miniature": "Indian miniature painting style, Pahari and Rajput school, flat perspective, fine detail, "
                 "gold borders, rich mineral colours, reverent, no text",
    "mural": "Kerala temple mural style, bold outlines, ochre, green and red palette, ornate, "
             "devotional, no text",
    "oil": "classical Indian oil painting in the style of late 19th century academic realism, "
           "soft divine light, rich colours, reverent, cinematic, no text",
    "soft3d": "soft stylised 3D animation, warm cinematic lighting, gentle colours, reverent, "
              "detailed, no text",
}

ap = argparse.ArgumentParser()
ap.add_argument("short_folder")
ap.add_argument("--scenes", type=int, default=3, help="how many scenes to test")
ap.add_argument("--channel", help="test this channel's art styles (art.styles in its config)")
a = ap.parse_args()
set_channel(a.channel)

folder = Path(a.short_folder)
if (folder / "story.json").exists():  # a Reddit story: its characters are filled in, as in the real run
    from pipeline.stories import image_prompt
    story = load_json(folder / "story.json")
    card = {"style": {"line": ""}, "setting": story.get("setting", ""),
            "characters": {c["id"]: c["description"] for c in story.get("characters", [])}}
    prompts = [image_prompt(sc, card) for sc in story["parts"][0]["scenes"]]
else:
    s = load_json(folder / "script.json")
    prompts = [full_prompt(sc["image_prompt"], "__none__").split(", ", 1)[1]  # drop the config style
               for sc in s["scenes"]]
styles = {k: " ".join(v.split()) for k, v in (cfg().get("art") or {}).get("styles", {}).items()} or STYLES
dest = folder / "style_test"
dest.mkdir(exist_ok=True)
wait_for_comfy()
for name, style in styles.items():
    for i, prompt in enumerate(prompts[:a.scenes], 1):
        p = dest / f"{name}_{i:02}.png"
        if p.exists():
            continue
        log(f"{name} scene {i}")
        render(f"{style}, {prompt}", p, seed=1000 + i)  # same seed per scene, so only the style changes
print(f"Compare images in {dest}")
