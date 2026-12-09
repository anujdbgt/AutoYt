"""Shared helpers: config, JSON files, FFmpeg calls, logging."""
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
_cfg = None
_channel = None


def set_channel(name: str | None) -> None:
    """Use channels/<name>/config.yaml on top of config.yaml. Each top-level section in the channel file
    replaces the whole section of config.yaml; sections it leaves out (comfyui, video...) are shared."""
    global _cfg, _channel
    if name and not (ROOT / "channels" / name / "config.yaml").exists():
        known = sorted(p.parent.name for p in (ROOT / "channels").glob("*/config.yaml"))
        raise SystemExit(f"Unknown channel '{name}'. Channels: {', '.join(known) or 'none'}")
    _channel, _cfg = name, None


def channel_dir() -> Path | None:
    """channels/<name>/ for the active channel, or None for the main (config.yaml) channel."""
    return ROOT / "channels" / _channel if _channel else None


def cfg() -> dict:
    global _cfg
    if _cfg is None:
        _cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        if _channel:
            _cfg.update(yaml.safe_load((channel_dir() / "config.yaml").read_text(encoding="utf-8")) or {})
            _cfg["channel"] = _channel
    return _cfg


def data_path(key_path: str, default: str) -> Path:
    """A file setting like music.list: relative to the channel folder for a channel, else to the project."""
    section, key = key_path.split(".")
    rel = (cfg().get(section) or {}).get(key) or default
    return (channel_dir() or ROOT) / rel


def log(msg: str) -> None:
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, data) -> None:
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _bin(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"{name} not found on PATH. Install FFmpeg (winget install Gyan.FFmpeg) and reopen the terminal.")
    return found


def ffmpeg(args, cwd=None) -> None:
    cmd = [_bin("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{' '.join(cmd)}\n{r.stderr[-2000:]}")


def duration(path) -> float:
    r = subprocess.run(
        [_bin("ffprobe"), "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def video_encoder_args() -> list:
    v = cfg()["video"]
    if v.get("encoder") == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(v["crf"]), "-b:v", "0"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(v["crf"])]
