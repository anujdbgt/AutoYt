"""Step 5: Ken Burns motion per scene, joined, with the voice on top."""
from .common import cfg, ffmpeg, log, video_encoder_args
from .voice import timings

MOVES = ["zoom_in", "pan_lr", "zoom_out", "pan_up"]


def motion_filter(move: str, frames: int) -> str:
    v = cfg()["video"]
    W, H, fps, z = v["width"], v["height"], v["fps"], v["zoom"]
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if move == "zoom_in":
        zx, x, y = f"1+{z}*on/{frames}", cx, cy
    elif move == "zoom_out":
        zx, x, y = f"1+{z}-{z}*on/{frames}", cx, cy
    elif move == "pan_lr":
        zx, x, y = "1.12", f"(iw-iw/zoom)*on/{frames}", cy
    else:  # pan_up
        zx, x, y = "1.12", cx, f"(ih-ih/zoom)*(1-on/{frames})"
    # Upscale first: zoompan on a small image looks jittery.
    return (f"scale={2*W}:{2*H}:force_original_aspect_ratio=increase,crop={2*W}:{2*H},"
            f"zoompan=z='{zx}':d={frames}:x='{x}':y='{y}':s={W}x{H}:fps={fps},format=yuv420p")


def make(s: dict, audio, imgs: list, out):
    final = out / "video_raw.mp4"
    if final.exists():
        return final
    fps = cfg()["video"]["fps"]
    cdir = out / "clips"
    cdir.mkdir(exist_ok=True)
    scenes = timings(out)["scenes"]
    offset = int(s.get("topic_id", 0) or 0) % len(MOVES)
    for i, (img, t) in enumerate(zip(imgs, scenes)):
        clip = cdir / f"{i + 1:02}.mp4"
        if clip.exists():
            continue
        frames = max(1, round(t["duration"] * fps))
        move = MOVES[(i + offset) % len(MOVES)]
        log(f"video: clip {i + 1}/{len(scenes)} ({move}, {t['duration']:.1f}s)")
        ffmpeg(["-i", img, "-vf", motion_filter(move, frames), "-frames:v", frames,
                *video_encoder_args(), clip])

    (out / "clips.txt").write_text("".join(f"file 'clips/{i:02}.mp4'\n" for i in range(1, len(scenes) + 1)),
                                   encoding="utf-8")
    ffmpeg(["-f", "concat", "-safe", "0", "-i", "clips.txt", "-c", "copy", "video_noaudio.mp4"], cwd=out)
    ffmpeg(["-i", "video_noaudio.mp4", "-i", "voice.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "video_raw.mp4"], cwd=out)
    return final
