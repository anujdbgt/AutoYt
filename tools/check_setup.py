"""Check that everything the pipeline needs is in place.  python tools\\check_setup.py"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
ok = True


def check(name, passed, fix=""):
    global ok
    ok &= bool(passed)
    print(f"[{'OK ' if passed else 'TODO'}] {name}" + ("" if passed else f"  ->  {fix}"))


check("FFmpeg on PATH", shutil.which("ffmpeg"), "winget install Gyan.FFmpeg, reopen terminal")
check("nvidia-smi works", shutil.which("nvidia-smi"), "update the NVIDIA driver")

from pipeline.claude_cli import _claude_bin  # noqa: E402

try:
    exe = _claude_bin()
    r = subprocess.run([exe, "-p", "--output-format", "json"], input="Reply with OK", capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120)
    check("claude -p works", r.returncode == 0 and '"is_error":false' in r.stdout.replace(" ", ""),
          "run `claude`, then /login with your subscription")
except Exception as e:
    check("Claude Code CLI installed", False, f"{e}")
check("ANTHROPIC_API_KEY not set", not os.environ.get("ANTHROPIC_API_KEY"), "remove the environment variable")

key = os.environ.get("SARVAM_API_KEY", "")
check("SARVAM_API_KEY in .env", key and key != "your_key_here", "copy .env.example to .env and paste your key")

fonts = list((ROOT / "fonts").glob("NotoSansDevanagari*.ttf"))
check("Noto Sans Devanagari in fonts/", fonts, "download the .ttf files into fonts/")

import requests  # noqa: E402

from pipeline.common import cfg  # noqa: E402

try:
    requests.get(cfg()["comfyui"]["url"] + "/system_stats", timeout=3).raise_for_status()
    check("ComfyUI running", True)
    names = requests.get(cfg()["comfyui"]["url"] + "/models/checkpoints", timeout=5).json()
    check("flux1-schnell-fp8.safetensors installed", "flux1-schnell-fp8.safetensors" in names,
          "put it in ComfyUI\\models\\checkpoints")
except Exception:
    c = cfg()["comfyui"]
    bat = Path(c.get("dir") or r"C:\ComfyUI") / c.get("start_script", "run_nvidia_gpu.bat")
    check(f"ComfyUI start script found ({bat})", bat.exists(), "set comfyui.dir in config.yaml")
    print("       (ComfyUI isn't running now; the image step will start it. Start it to check the model.)")

check("client_secret.json present", (ROOT / "client_secret.json").exists(), "Google Cloud setup, Step 8")
check("music tracks listed in music.csv", len((ROOT / "music.csv").read_text(encoding="utf-8").splitlines()) > 1,
      "optional: add YouTube Audio Library tracks (Step 7)")

print("\nAll set." if ok else "\nSome items still to do.")
