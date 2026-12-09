"""Offline test of the video, caption and music stages with fake voice and images.
Needs only FFmpeg: no Claude, Sarvam or ComfyUI.  python tools\\smoke_test.py
Result: output\\_smoketest\\final_music.mp4
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pipeline import captions, images, music, video, voice  # noqa: E402
from pipeline.common import ffmpeg, log, save_json  # noqa: E402

COLORS = ["0x1a2a6c", "0xb21f1f", "0xfdbb2d", "0x16a085", "0x8e44ad", "0x2c3e50"]

script = {
    "title": "गणेश जी का दांत क्यों टूटा?", "hook": "गणेश जी का एक दांत टूटा क्यों है?",
    "scenes": [
        {"narration": "गणेश जी का एक दांत टूटा क्यों है? इसकी कथा बहुत सुंदर है।", "image_prompt": "Ganesha"},
        {"narration": "ब्रह्माण्ड पुराण के अनुसार परशुराम कैलाश पर्वत पर शिव जी से मिलने आए।", "image_prompt": "Shiva"},
        {"narration": "द्वार पर गणेश जी पहरा दे रहे थे और उन्होंने परशुराम को रोक दिया।", "image_prompt": "x"},
        {"narration": "क्रोध में परशुराम ने अपना फरसा चलाया, जो स्वयं शिव जी ने उन्हें दिया था।", "image_prompt": "x"},
        {"narration": "पिता के अस्त्र का सम्मान करते हुए गणेश जी ने वार अपने दांत पर लिया।", "image_prompt": "x"},
        {"narration": "इसीलिए वे एकदंत कहलाते हैं। आपको कौन सी कथा सुननी है? कमेंट में बताइए।", "image_prompt": "x"},
    ],
    "source_line": "स्रोत: ब्रह्माण्ड पुराण", "description": "test", "tags": ["test"], "names_used": [],
    "music_mood": "calm", "topic_id": "0", "series": "Ankahi Kathayein",
}


def fake_tts(text, path, speaker=None, pace=None):
    secs = max(2.0, len(text.split()) * 0.38)  # roughly Hindi speaking speed
    ffmpeg(["-f", "lavfi", "-i", f"sine=frequency=220:sample_rate=48000:duration={secs:.2f}",
            "-af", "volume=0.2", "-ac", "1", path])


def fake_render(prompt, path, seed=None, wf_file=None):
    i = int(Path(path).stem) - 1
    ffmpeg(["-f", "lavfi", "-i", f"gradients=s=768x1344:c0={COLORS[i % 6]}:c1=0xffffff:duration=1:speed=0.01",
            "-frames:v", "1", path])


voice.tts = fake_tts
images.render = fake_render
images.wait_for_comfy = lambda: None

out = ROOT / "output" / "_smoketest"
shutil.rmtree(out, ignore_errors=True)
out.mkdir(parents=True)
save_json(out / "script.json", script)
a = voice.make(script, out)
imgs = images.make(script, out)
v = video.make(script, a, imgs, out)
f = captions.make(script, v, out)
f = music.make(script, f, out)
log(f"Smoke test OK: {f}")
