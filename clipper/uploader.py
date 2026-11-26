import json
import os
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

from clipper.utils import log,short_path

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads_state.json")
ET = ZoneInfo("America/New_York")
UPLOAD_HOUR = 8
UPLOAD_MINUTE = 0

ENV_PATH = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))
load_dotenv(ENV_PATH, override=True)

YT_CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "client_secret.json")
YT_TOKEN_PATH = os.environ.get("YT_TOKEN_PATH", "token.json")
META_PAGE_TOKEN = os.environ.get("META_PAGE_TOKEN", "")
IG_ACCOUNT_ID = os.environ.get("IG_ACCOUNT_ID", "")
META_API_VERSION = "v25.0"
UPLOAD_START_DATE = os.environ.get("UPLOAD_START_DATE", "")


def load_state():
    if not os.path.exists(STATE_PATH):
        return {"daily": {}, "uploaded": []}
    with open(STATE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def _effective_today():
    today = datetime.now(ET).date()
    if UPLOAD_START_DATE:
        try:
            start = datetime.strptime(UPLOAD_START_DATE, "%Y-%m-%d").date()
            if start > today:
                today = start
        except ValueError:
            pass
    return today


def _reset_daily(state, platform):
    today = _effective_today().isoformat()
    daily = state.setdefault("daily", {})
    slot = daily.get(platform)
    if not slot or slot.get("date") != today:
        daily[platform] = {"date": today, "used": False}
    return state


def _latest_scheduled_dt(state, platform):
    latest = None
    for item in state.get("uploaded", []):
        if item.get("platform") != platform:
            continue
        raw = item.get("scheduled_for")
        if not raw:
            continue
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ET)
        else:
            dt = dt.astimezone(ET)
        if latest is None or dt > latest:
            latest = dt
    return latest


def next_publish_time(state, platform):
    state = _reset_daily(state, platform)
    now = datetime.now(ET)
    today = _effective_today()
    slot = state["daily"][platform]

    latest_dt = _latest_scheduled_dt(state, platform)
    if latest_dt is not None:
        base_date = max(today, (latest_dt + timedelta(days=1)).date())
        candidate = datetime.combine(base_date, time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)
    else:
        candidate = datetime.combine(today, time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)
        if slot["used"] or now >= candidate:
            candidate = datetime.combine(today + timedelta(days=1), time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)

    state["daily"][platform]["used"] = True
    return candidate.isoformat(), state


def is_uploaded(state, clip_path, platform):
    for item in state.get("uploaded", []):
        if item.get("clip") == clip_path and item.get("platform") == platform:
            return True
    return False


def record_upload(state, clip_path, platform, video_id, scheduled_for):
    state.setdefault("uploaded", []).append({
        "clip": clip_path,
        "platform": platform,
        "video_id": video_id,
        "scheduled_for": scheduled_for,
        "uploaded_at": datetime.now(ET).isoformat()
    })
    return state


def schedule_youtube(clip_path, title=None, tags=None):
    if not os.path.exists(YT_CLIENT_SECRET):
        log("WARN", f"[youtube] client secret not found at {YT_CLIENT_SECRET}, skipping.")
        return load_state()
    state = load_state()
    if is_uploaded(state, clip_path, "youtube"):
        log("INFO", f"[youtube] already scheduled: {short_path(clip_path)}")
        return state
    scheduled_for, state = next_publish_time(state, "youtube")

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request

    SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
    creds = None
    if os.path.exists(YT_TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(YT_TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(YT_CLIENT_SECRET, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(YT_TOKEN_PATH, "w") as token:
            token.write(creds.to_json())

    youtube = build("youtube", "v3", credentials=creds)
    if not title:
        title = os.path.splitext(os.path.basename(clip_path))[0].replace("-", " ")
    if not tags:
        tags = ["podcast", "shorts"]
    body = {
        "snippet": {
            "title": title,
            "description": "podcast highlight.",
            "tags": tags,
            "categoryId": "24"
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": scheduled_for
        }
    }
    media = MediaFileUpload(clip_path, mimetype="video/mp4", resumable=True)
    response = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    video_id = response["id"]

    state = record_upload(state, clip_path, "youtube", video_id, scheduled_for)
    save_state(state)
    log("INFO", f"[youtube] scheduled {short_path(clip_path)} -> {scheduled_for} (id={video_id})")
    return state


def schedule_meta(clip_path, caption=None, tags=None, ig_video_url=None):
    if not META_PAGE_TOKEN:
        log("WARN", "[meta] META_PAGE_TOKEN not set, skipping.")
        return load_state()
    state = load_state()
    if is_uploaded(state, clip_path, "meta"):
        log("INFO", f"[meta] already scheduled: {short_path(clip_path)}")
        return state
    scheduled_for, state = next_publish_time(state, "meta")

    import requests
    publish_ts = int(datetime.fromisoformat(scheduled_for).timestamp())

    fb_url = f"https://graph.facebook.com/{META_API_VERSION}/me/videos"
    with open(clip_path, "rb") as video_file:
        fb_resp = requests.post(fb_url, data={
            "access_token": META_PAGE_TOKEN,
            "description": caption or "podcast highlight.",
            "published": "false",
            "scheduled_publish_time": publish_ts
        }, files={"file": video_file})
    fb_data = fb_resp.json()
    fb_id = fb_data.get("id", "")
    if not fb_id:
        log("WARN", f"[meta] fb upload failed: {fb_data}")

    ig_id = ""
    if IG_ACCOUNT_ID:
        # Graph API REELS container creation requires a publicly reachable HTTPS video_url.
        if ig_video_url and ig_video_url.startswith(("http://", "https://")):
            init_url = f"https://graph.facebook.com/{META_API_VERSION}/{IG_ACCOUNT_ID}/media"
            init_resp = requests.post(init_url, data={
                "access_token": META_PAGE_TOKEN,
                "media_type": "REELS",
                "video_url": ig_video_url,
                "caption": caption or "podcast highlight.",
            })
            init_data = init_resp.json()
            container_id = init_data.get("id", "")
            if container_id:
                pub_url = f"https://graph.facebook.com/{META_API_VERSION}/{IG_ACCOUNT_ID}/media_publish"
                pub_resp = requests.post(pub_url, data={
                    "access_token": META_PAGE_TOKEN,
                    "creation_id": container_id
                })
                ig_id = pub_resp.json().get("id", "")
            else:
                log("WARN", f"[meta] ig container failed: {init_data}")
        else:
            log("WARN", "[meta] skipping ig reel; provide a public http/https ig_video_url")

    video_id = f"fb:{fb_id} ig:{ig_id}"
    state = record_upload(state, clip_path, "meta", video_id, scheduled_for)
    save_state(state)
    log("INFO", f"[meta] scheduled {short_path(clip_path)} -> {scheduled_for} (id={video_id})")
    return state
