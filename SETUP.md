# MythShorts: your to-do list

The code, folders, config, prompts, ComfyUI workflow, font and Python environment are ready in this folder.
What's left needs your accounts, your ears or your eyes. Run this anytime to see what is still missing:

```powershell
.venv\Scripts\python.exe tools\check_setup.py
```

## Already done for you

- FFmpeg 9.0.2 (full build with Hindi text shaping) and Python 3.12 installed via winget
- `.venv` with all packages; `git init`
- Noto Sans Devanagari Regular + Bold in `fonts/`
- All pipeline stages in `pipeline/`, orchestrator `run.py`, `daily.bat`
- `workflows/flux_schnell_api.json` (FLUX schnell, 768x1344, 4 steps, euler/simple); node IDs auto-detected
- Offline smoke test passed: `output/_smoketest/final.mp4` (fake beep voice and gradient images, real captions)

## Your actions, in order

### 1. Claude Code CLI (Step 0.4), 5 min
```powershell
irm https://claude.ai/install.ps1 | iex
claude
```
Inside Claude Code run `/login` and choose your subscription (not an API key). Then check: `claude -p "Reply with OK"`.

### 2. Sarvam key (Step 0.6 / 3.1), 5 min
Create an account at dashboard.sarvam.ai, copy the API key, then:
```powershell
copy .env.example .env
notepad .env
```

### 3. ComfyUI + FLUX schnell (Step 0.3 / 4.1), 30-60 min (downloads)
1. Download the Windows portable NVIDIA build from github.com/comfyanonymous/ComfyUI/releases, unzip so that
   `run_nvidia_gpu.bat` sits in `C:\ComfyUI` (or change `comfyui.dir` in `config.yaml`).
   You never need to start ComfyUI for a run: the image step starts it minimised if it isn't running.
2. Put `flux1-schnell-fp8.safetensors` (Comfy-Org repackage on Hugging Face) in `ComfyUI\models\checkpoints`.
   Do not use FLUX dev (non-commercial).
3. Optional, to try it by hand: run `run_nvidia_gpu.bat`, open http://127.0.0.1:8188. Optionally install ComfyUI-Manager.
4. Optional: drag `workflows/flux_schnell_api.json` into ComfyUI to test it by hand. If you build your own
   workflow instead, export it with Workflow -> Export (API) to the same path.

### 4. First test scripts (Step 2), Day 2
```powershell
.venv\Scripts\Activate.ps1
python run.py --topic 1 --no-upload
```
This makes the script (Claude + fact check), voice, images, video and captions in `output\<date>_1\`.
Read `script.json` and `factcheck.json` yourself. Repeat for topics 2 and 3. Add the mistakes you see as new rules in `prompts\script.md`.
Edit `topics.csv` to queue your own topics (status `todo`). You don't have to: when fewer than 5 `todo` topics
are left, `run.py` asks Claude for 10 more (settings under `topics:` in `config.yaml`, including a `guidance` line
to steer them). To add some now: `python run.py --add-topics 10`. Glance over new rows and delete or edit any
you don't want; check the `source` column especially.

**Research-driven topics.** When Claude adds topics it first searches the web for Hindu festivals in the next
45 days, stories that are currently popular, and visual styles that do well. Its notes are saved in
`research\<date>.md`. Each new topic gets `publish_by` (for festival topics, 2-3 days before the festival), `why`
and `visual_notes` (used when writing image prompts). A festival topic jumps the queue 10 days before its
`publish_by` date (`topics.lead_days`), and the run log shows "PUBLISH BY" so you know to publish it in time.

**Festival timeline.** For each festival at least 16 days away, Claude plans a collection "<Festival> Stories":
4 build-up Shorts to publish 21-10 days before, and 1 "today is <festival>" Short to publish on the day
(settings under `festivals:` in `config.yaml`). Closer festivals get 1-2 quick Shorts only.

**Long-form videos.** At the end of every run, `run.py` checks whether a collection is due for a long-form video:
- festival collection: at least 3 finished Shorts, built when all its Shorts are done or 7 days before the
  festival at the latest, so it can be public 5 days before (`longform.festival_days_before`);
- evergreen collection: 6 finished Shorts (`longform.min_shorts`).
It builds at most one per run: Claude orders the Shorts and writes the title, description, tags, intro and outro;
Sarvam voices the intro and outro; FFmpeg makes a 1920x1080 video (each Short framed over a blurred copy of itself,
captions, a "भाग N" card per chapter, music under it all) plus `thumbnail.jpg`. It uploads as private with chapters
in the description and tries to set the thumbnail (custom thumbnails need a phone-verified channel; otherwise upload
`thumbnail.jpg` in Studio). Files go to `output\longform\<collection>\`. The log shows the links and "PUBLISH BY".
- Build one by hand: `python run.py --longform "Gita Jayanti Stories"` (add `--no-upload` to only build it).
- See every collection's state: `python tools\longform_report.py`.
- To redo part of it, delete that file (e.g. `thumbnail.jpg` or `plan.json`) and `final.mp4`, then run again.
- After publishing, link each festival Short to the long-form in Studio (Shorts: "Related video").

**Tags and hashtags.** Each Short gets 20-35 tags (up to YouTube's 500-character limit), in this order: Claude's
story tags (characters in English and Hindi, the story, the scripture, phrases people search), then the names
devotees use for each deity in the story (`deity_tags` in `config.yaml`, e.g. Shiva -> महादेव, Bholenath,
Har Har Mahadev), the series and collection, then channel-wide `youtube.base_tags`. The description ends with
at most 6 hashtags: 2 for the story, 1 per main deity (e.g. #mahadev), then `youtube.hashtags`. YouTube shows
the first 3 above the title. Add a deity to `deity_tags` whenever a new one shows up often. The tags used are saved
in `upload.json`; `python tools	ags.py <id>` prints them to paste into Studio for an older upload.

**How many per day.** `daily.count` in `config.yaml` (default 1), or `python run.py --count 3` for a one-off batch.

**Collections (for long-form videos later).** The `collection` column groups connected Shorts, e.g.
"Mahabharata: Kurukshetra War". New topics from Claude get one automatically, and about two thirds extend existing
collections. You can type or change a collection name yourself; topics with a blank collection are grouped with
`python run.py --group-topics`. See which Shorts belong together and which collections are ready (6 finished Shorts,
setting `longform.min_shorts`) with `python tools\longform_report.py`.

### 5. Pick the narrator (Step 3.5), Day 3
```powershell
python tools\voice_audition.py output\<date>_1
```
Listen to the files in `output\<date>_1\audition\`, then set `voice.speaker` and `voice.pace` in `config.yaml`.
Add any mispronounced names to `pronunciation.csv` (`word,say`). To revoice: delete `voice.wav`, `timings.json`, the
`voice\` folder and everything after it (`clips\`, `video_raw.mp4`, `final.mp4`, `final_music.mp4`), then rerun.

### 6. Pick the visual style (Step 4.3), Day 4
```powershell
python tools\style_test.py output\<date>_1
```
Compare `output\<date>_1\style_test\`, then put the winning style line in `config.yaml` under `styles`.
Check the `iconography` list in `config.yaml` matches how you want each deity drawn.

### 7. Music library (Step 7), Day 6, 30 min
In YouTube Studio -> Audio Library, download 15-20 calm/devotional tracks that need no attribution into `music\`,
and list them in `music.csv`:
```csv
file,mood,title
flute_morning.mp3,calm,Flute Morning
```
Moods: `calm`, `dramatic`, `uplifting`. Never use film songs, popular bhajan recordings or Suno free-plan tracks.

### 8. Google Cloud for uploads (Step 8), 20 min
1. console.cloud.google.com -> new project `mythshorts`.
2. APIs & Services -> Library -> enable YouTube Data API v3.
3. OAuth consent screen -> External -> app name + your email -> add yourself as a test user.
4. Credentials -> Create OAuth client ID -> Desktop app -> download JSON as `client_secret.json` into this folder.
5. Set the consent screen's publishing status to **In production** (otherwise sign-in expires after 7 days).
6. First upload: `python run.py --topic 1`. A browser opens to sign in (accept the "unverified app" warning for your
   own app); `token.json` is saved and reused after that.

### 9. Schedule the daily run (Step 9), Day 7
Task Scheduler -> Create Task:
- Trigger: Daily at a fixed time
- Action: Start a program -> `C:\Users\anujd\Documents\Religious YT Auto\daily.bat`
- Conditions: tick "Wake the computer to run this task"
- Settings: tick "Run task as soon as possible after a scheduled start is missed"
- Leave the PC in sleep, not shut down. Logs go to `logs\run.log`.

Then run end to end 3 times and fix what breaks.

### Every day: review (10-15 min)
Open the private Short in YouTube Studio (link in `output\<folder>\upload.json`) and check: claims match the source,
names pronounced right, images reverent with no warped faces or stray text, captions correct and in sync,
title/description sensible. Then switch it from Private to Public (or schedule it).

## How the pipeline works

| Stage | Module | Output in `output\<date>_<id>\` |
| --- | --- | --- |
| Script + fact check | `pipeline/script.py` | `script.json`, `factcheck.json` |
| Voice | `pipeline/voice.py` | `voice\01.wav...`, `voice.wav`, `timings.json` |
| Images | `pipeline/images.py` | `images\01.png...` |
| Motion + edit | `pipeline/video.py` | `clips\`, `video_raw.mp4` |
| Captions | `pipeline/captions.py` | `captions.ass`, `final.mp4` |
| Music | `pipeline/music.py` | `final_music.mp4` |
| Upload | `pipeline/upload.py` | `upload.json` |

- Each stage is skipped if its output exists, so delete a file to redo that stage (and the ones after it).
- If the fact check fails twice, the topic is marked `needs_review` in `topics.csv` and the run stops;
  see `factcheck.json` and `script_needs_review.json`.
- On success the topic is marked `done`.
- Faster encoding: set `video.encoder: h264_nvenc` in `config.yaml`.
