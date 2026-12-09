"""Step 8: upload the Short to YouTube as private."""
import os
import re

from .common import ROOT, cfg, data_path, load_json, log, save_json

# upload: send videos. readonly: see which channel we're signed in to and each video's status.
SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]
SECRET = ROOT / "client_secret.json"  # one Google Cloud app for every channel


def token_path():
    """The saved YouTube sign-in: token.json, or channels/<name>/token.json for a channel."""
    return data_path("youtube.token_file", "token.json")


def yt():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    TOKEN = token_path()
    creds = None
    if TOKEN.exists():
        # No scopes argument: use the scopes actually granted in token.json, so the check below is real.
        creds = Credentials.from_authorized_user_file(str(TOKEN))
        if not creds.has_scopes(SCOPES):  # older sign-in without read access: sign in again
            creds = None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            from google.auth.exceptions import RefreshError
            try:
                creds.refresh(Request())
            except RefreshError as e:
                log(f"upload: YouTube sign-in expired or was revoked ({e.args[0] if e.args else e})")
                creds = None
        if not creds or not creds.valid:
            if os.environ.get("MYTHSHORTS_SCHEDULED"):  # nobody is at the PC to sign in: don't wait forever
                raise RuntimeError(
                    "YouTube sign-in needed. The video is built; sign in and upload it with:\n"
                    "    python tools\\youtube_check.py --signin\n"
                    "    python run.py --topic <id>\n"
                    "If this happens every 7 days, set the Google Cloud consent screen to 'In production' "
                    "(SETUP.md, Step 8.5).")
            if not SECRET.exists():
                raise RuntimeError("client_secret.json missing: see Step 8 in SETUP.md")
            flow = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


GENERIC = {"shorts", "short", "ytshorts", "youtubeshorts", "viral", "viralvideo", "viralshort",
           "trending", "shortsfeed", "foryou", "fyp", "explore"}


def _key(t: str) -> str:
    return re.sub(r"[\s#_\-?!.,:;|'’\"()]", "", str(t)).lower()


def deities(names) -> list[str]:
    """Deities in config `deity_tags` that appear in `names` (names_used, tags...). The deity's key and
    its first 3 tags are its names; matching is on whole items, so "Ram" never matches "Parashurama"."""
    known = {}
    for name, d in (cfg().get("deity_tags") or {}).items():
        for x in [name] + list(d.get("tags", []))[:3]:
            known.setdefault(_key(x), name)
    found = []  # in the order the story names them, so the main character comes first
    for n in names:
        name = known.get(_key(n))
        if name and name not in found:
            found.append(name)
    return found


def build_tags(own, names, extra=(), budget=None) -> list[str]:
    """Video tags in priority order, trimmed to YouTube's 500-character limit.
    own: tags Claude wrote; names: characters (names_used); extra: series, festival, collection."""
    y = cfg()["youtube"]
    budget = budget or y.get("tag_chars", 480)
    dt = cfg().get("deity_tags") or {}
    found = [dt[n].get("tags", []) for n in deities(list(names) + list(own))]
    own = [t for t in own if t]
    order = own[:8] + [t for d in found for t in d[:4]] + own[8:] + list(extra) \
        + [t for d in found for t in d[4:]] + list(y.get("base_tags", []))
    out, seen, used = [], set(), 0
    for t in order:
        t = str(t).replace("#", "").replace(",", " ").strip()[:100]
        k = _key(t)
        if not t or k in seen or k in GENERIC:
            continue
        cost = len(t) + (2 if " " in t else 0) + (1 if out else 0)
        if used + cost > budget:
            continue
        out.append(t)
        seen.add(k)
        used += cost
    return out


def build_hashtags(own, names, shorts=True) -> list[str]:
    """Story hashtags first (YouTube shows the first 3 above the title), then deity, then channel ones."""
    y = cfg()["youtube"]
    dt = cfg().get("deity_tags") or {}
    order = list(own or [])[:2] + [dt[n]["hashtags"][0] for n in deities(names)[:2] if dt[n].get("hashtags")]
    order += [h for h in y.get("hashtags", []) if shorts or h.lower() != "#shorts"]
    out, seen = [], set()
    for h in order:
        h = "#" + re.sub(r"[\s#,]", "", str(h))
        if len(h) > 1 and _key(h) not in seen:
            out.append(h)
            seen.add(_key(h))
    return out[:y.get("max_hashtags", 6)]


def strip_hashtags(text: str) -> str:
    return re.sub(r"[ \t]*#[^\s#]+", "", text or "").strip()


def description(s: dict) -> str:
    names = s.get("names_used", []) + s.get("tags", [])
    tags = build_hashtags(s.get("hashtags", []), names)
    return "\n\n".join([s["hook"], strip_hashtags(s["description"]), s["source_line"],
                        " ".join(tags)])[:4900]


def video_tags(s: dict) -> list[str]:
    extra = [s.get("series", ""), s.get("collection", "")]
    return build_tags(s.get("tags", []), s.get("names_used", []), extra)


def set_thumbnail(vid: str, image) -> bool:
    """Custom thumbnails need a verified channel (phone verification in YouTube Studio)."""
    from googleapiclient.http import MediaFileUpload
    try:
        yt().thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(image))).execute()
        return True
    except Exception as e:
        log(f"upload: thumbnail not set ({str(e)[:200]}). Upload thumbnail.jpg in Studio; "
            "custom thumbnails need a phone-verified channel.")
        return False


def upload(path, s: dict, desc: str | None = None, publish_at: str | None = None) -> str:
    from googleapiclient.http import MediaFileUpload

    y = cfg()["youtube"]
    body = {"snippet": {"title": s["title"][:100], "description": (desc or description(s))[:4900],
                        "tags": s["tags"] if s.get("final_tags") else video_tags(s), "categoryId": y["category_id"],
                        "defaultLanguage": y.get("language", "hi"),
                        "defaultAudioLanguage": y.get("language", "hi")},
            "status": {"privacyStatus": y["privacy"], "selfDeclaredMadeForKids": False}}
    if publish_at:  # scheduled: stays private until then, then YouTube makes it public
        body["status"].update(privacyStatus="private", publishAt=publish_at)
    req = yt().videos().insert(part="snippet,status", body=body,
                               media_body=MediaFileUpload(str(path), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]


def channel(y=None) -> dict:
    items = (y or yt()).channels().list(part="snippet", mine=True).execute().get("items", [])
    if not items:
        raise RuntimeError("This Google account has no YouTube channel. Sign in with the channel's account.")
    return {"id": items[0]["id"], "title": items[0]["snippet"]["title"]}


def video_status(vid: str, y=None) -> dict | None:
    items = (y or yt()).videos().list(part="snippet,status,processingDetails", id=vid).execute().get("items", [])
    if not items:
        return None
    v = items[0]
    st = v["status"]
    return {"channel_id": v["snippet"]["channelId"], "channel": v["snippet"]["channelTitle"],
            "title": v["snippet"]["title"], "privacy": st.get("privacyStatus"),
            "upload_status": st.get("uploadStatus"), "rejection": st.get("rejectionReason"),
            "failure": st.get("failureReason"),
            "processing": v.get("processingDetails", {}).get("processingStatus")}


def make(s: dict, video, out) -> str:
    p = out / "upload.json"
    if p.exists():
        return load_json(p)["id"]
    ch = channel()
    log(f"upload: sending to YouTube channel '{ch['title']}' ({ch['id']}) as private")
    vid = upload(video, s)
    save_json(p, {"id": vid, "channel": ch["title"], "channel_id": ch["id"],
                  "publish_by": s.get("publish_by", ""), "tags": video_tags(s),
                  "url": f"https://youtube.com/shorts/{vid}",
                  "studio": f"https://studio.youtube.com/video/{vid}/edit"})
    log("upload: done")
    return vid


def links(out) -> str:
    """The links for a finished upload, ready to print."""
    u = load_json(out / "upload.json")
    when = f"  PUBLISH BY: {u['publish_by']} (festival timing)\n" if u.get("publish_by") else ""
    return (when + f"  Channel: {u.get('channel', '?')}\n"
            f"  Watch:   {u['url']}   (private: open it while signed in to the channel)\n"
            f"  Studio:  {u['studio']}   (review, then set Visibility to Public)")
