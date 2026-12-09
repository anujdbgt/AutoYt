# Sach Ya Bhram (सच या भ्रम): setup

Real unexplained experiences from Reddit, retold in Hindi. Each story becomes 4 Shorts (भाग 1-4) and one long
video with a "सच या भ्रम?" analysis. Every story gets its own narrator voice and art style, kept for all its
parts. It runs from the same project as MythShorts, which is unchanged.

Settings: `channels/sach_ya_bhram/config.yaml`. Everything below runs in the project folder with
`.venv\Scripts\Activate.ps1` first.

## 1. The YouTube channel, 10 min
1. In YouTube, create a new channel named **Sach Ya Bhram** under your Google account (a brand account),
   and check the handle you want (e.g. @sachyabhram) is free.
2. Sign the pipeline in to it:
   ```powershell
   python run.py --channel sach_ya_bhram --signin
   ```
   In the browser, pick your Google account **and then the Sach Ya Bhram channel** (not MythShorts).
   The sign-in is saved in `channels\sach_ya_bhram\token.json`, separate from MythShorts.
   Check it with `python tools\youtube_check.py --channel sach_ya_bhram`.

## 2. Stories: paste them in
You choose the stories. Open this file in Notepad (it is created on the first run):
```
channels\sach_ya_bhram\inbox\stories_to_add.txt
```
For each story you like on Reddit (e.g. r/Glitch_in_the_Matrix, r/Thetruthishere, r/Paranormal), paste the
post's link on one line and its full text below it. Put a line of `=====` between stories:
```
https://www.reddit.com/r/Glitch_in_the_Matrix/comments/abc123/the_road_that_looped/
Last winter I was driving home from my night shift...
=====
https://www.reddit.com/r/Thetruthishere/comments/def456/...
It happened when I was twelve...
=====
```
Save the file (Encoding: UTF-8). On the next run the stories go into `channels\sach_ya_bhram\stories.csv`,
the file is emptied for your next batch, and a copy is kept in `inbox\imported\`. The link gives the
subreddit for the on-screen credit and stops the same post being added twice; Claude writes the title.

One story is used every 4 days, so 2-3 new stories a week keep the channel going.
Good picks: first-person accounts told as true, with a clear sequence of events and a strange moment.
Skip questions ("has this happened to anyone?"), fiction, real crimes and anything graphic.

`stories.csv` shows every story and its status: `new` (waiting), `picked` (being made), `done`, or `rejected`
(Claude's reason is in `note`). Change a row's status to `skipped` to never use it.

## 3. Music, 20 min
From YouTube Studio's Audio Library, download 10-15 eerie, suspense or ambient tracks that need no
attribution into the shared `music\` folder, then list them in `channels\sach_ya_bhram\music.csv`:
```csv
file,mood,title
dark_hallway.mp3,eerie,Dark Hallway
```
Moods: `eerie`, `tense`, `calm`. Without tracks, videos are made without music.

## 4. First story without uploading, then pick voices and styles
```powershell
python run.py --channel sach_ya_bhram --count 1 --no-upload
```
Files go to `output\sach_ya_bhram\<date>_<id>\`: `story.json` (the Hindi script), `card.json` (voice and style
chosen), `part_1..4\final_music.mp4` (the Shorts), `long\final_16x9.mp4` and `long\thumbnail.jpg`.

Listen to all voices in the pool, and see all art styles, on that story:
```powershell
python tools\voice_audition.py output\sach_ya_bhram\<story folder> --channel sach_ya_bhram --paces 1.0
python tools\style_test.py output\sach_ya_bhram\<story folder> --channel sach_ya_bhram
```
In `channels\sach_ya_bhram\config.yaml`, delete voices you don't like from `voice.pool` (check each
voice's `gender` is right) and styles you don't like from `art.styles`.

To redo a step for a story, delete its file and run again, e.g. `card.json` plus `voice\`, `images\`
and the `part_*` and `long` folders for a new voice and style.

## 5. Daily runs
Run once by hand with upload: `python run.py --channel sach_ya_bhram`. It uploads the long video and the
4 parts as **private**, and prints a posting plan: one part per day, the long video on Part 1's day.

Then schedule `daily_sach.bat` in Task Scheduler like `daily.bat`, at a different time (both need the GPU).
It makes a new story only when fewer than 3 days of parts are planned (`daily.buffer_days`).

After each upload, in YouTube Studio:
- review each video, then publish it on its planned day (or set `youtube.schedule: true` later so YouTube
  publishes them on their days by itself);
- set each Short's **Related video** to the long video (YouTube's API can't do this).
