"""Step 4: one image per scene through ComfyUI's local API."""
import json
import random
import re
import subprocess
import time
from pathlib import Path

import requests

from .common import ROOT, cfg, log


def comfy_url() -> str:
    return cfg()["comfyui"]["url"].rstrip("/")


def comfy_up() -> bool:
    try:
        requests.get(f"{comfy_url()}/system_stats", timeout=5).raise_for_status()
        return True
    except requests.RequestException:
        return False


def start_comfy() -> None:
    """Launch ComfyUI in its own minimised window; it keeps running after the pipeline ends."""
    c = cfg()["comfyui"]
    folder = Path(c.get("dir") or r"C:\ComfyUI")
    bat = folder / c.get("start_script", "run_nvidia_gpu.bat")
    if not bat.exists():
        raise RuntimeError(f"ComfyUI not running and {bat} not found. Set comfyui.dir in config.yaml.")
    log(f"images: starting ComfyUI ({bat})")
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7  # SW_SHOWMINNOACTIVE: minimised, doesn't steal focus
    subprocess.Popen(["cmd", "/c", str(bat)], cwd=folder, startupinfo=si,
                     creationflags=subprocess.CREATE_NEW_CONSOLE)


def wait_for_comfy() -> None:
    if comfy_up():
        return
    if cfg()["comfyui"].get("auto_start", True):
        start_comfy()
    limit = cfg()["comfyui"]["wait_for_start"]
    t0 = time.time()
    while not comfy_up():
        if time.time() - t0 > limit:
            raise RuntimeError(f"ComfyUI not reachable at {comfy_url()} after {limit}s. "
                               "Check its window for errors.")
        time.sleep(3)
    log(f"images: ComfyUI ready after {time.time() - t0:.0f}s")


def _nodes(wf: dict) -> tuple[str, str, str]:
    c = cfg()["comfyui"]
    ks = c.get("seed_node") or next(k for k, n in wf.items() if n["class_type"].startswith("KSampler"))
    pos = c.get("prompt_node") or wf[ks]["inputs"]["positive"][0]
    seed_key = "noise_seed" if "noise_seed" in wf[ks]["inputs"] else "seed"
    return pos, ks, seed_key


def render(prompt_text: str, path, seed: int | None = None, wf_file: str | None = None) -> None:
    c = cfg()["comfyui"]
    wf = json.loads((ROOT / (wf_file or c["workflow"])).read_text(encoding="utf-8"))
    pos, ks, seed_key = _nodes(wf)
    wf[pos]["inputs"]["text"] = prompt_text
    wf[ks]["inputs"][seed_key] = seed if seed is not None else random.randint(0, 2**32 - 1)

    r = requests.post(f"{comfy_url()}/prompt", json={"prompt": wf}, timeout=30)
    if r.status_code >= 400:
        raise RuntimeError(f"ComfyUI rejected the workflow: {r.text[:1000]}")
    pid = r.json()["prompt_id"]

    t0 = time.time()
    while True:
        h = requests.get(f"{comfy_url()}/history/{pid}", timeout=30).json()
        if pid in h:
            break
        if time.time() - t0 > c["timeout"]:
            raise RuntimeError("ComfyUI timed out on an image")
        time.sleep(1)
    entry = h[pid]
    if entry.get("status", {}).get("status_str") == "error":
        raise RuntimeError(f"ComfyUI error: {entry['status'].get('messages')}")
    img = next(o["images"][0] for o in entry["outputs"].values() if o.get("images"))
    data = requests.get(f"{comfy_url()}/view", params=img, timeout=60).content
    with open(path, "wb") as f:
        f.write(data)


def style_for(series: str) -> str:
    styles = cfg()["styles"]
    return " ".join(str(styles.get(series) or styles["default"]).split())


def full_prompt(image_prompt: str, series: str) -> str:
    extra = [desc for name, desc in (cfg().get("iconography") or {}).items()
             if re.search(rf"\b{re.escape(name)}\b", image_prompt, re.IGNORECASE)]
    return ", ".join([style_for(series), image_prompt, *extra])


def make(s: dict, out) -> list:
    idir = out / "images"
    idir.mkdir(exist_ok=True)
    paths = [idir / f"{i:02}.png" for i in range(1, len(s["scenes"]) + 1)]
    todo = [(p, sc) for p, sc in zip(paths, s["scenes"]) if not p.exists()]
    if todo:
        wait_for_comfy()
    for p, sc in todo:
        log(f"images: {p.name}")
        render(full_prompt(sc["image_prompt"], s.get("series", "")), p)
    return paths
