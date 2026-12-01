import json
import os
import time as pytime
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

from clipper.utils import log, short_path, default_title

from clipper.config import (
    ET, UPLOAD_HOURS, UPLOAD_MINUTE, ENV_PATH,
)

load_dotenv(ENV_PATH, override=True)

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads_state.json")
YT_CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "client_secret.json")
YT_TOKEN_PATH = os.environ.get("YT_TOKEN_PATH", "token.json")
META_PAGE_TOKEN = os.environ.get("META_PAGE_TOKEN", "")
IG_ACCOUNT_ID = ""  # Instagram upload disabled
META_API_VERSION = "v25.0"


def load_state():
    if not os.path.exists(STATE_PATH):
        return []
    with open(STATE_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def _latest_scheduled_dt(state, platform):
    latest = None
    for item in state:
        if platform is not None and item.get("platform") != platform or item.get("status") != "success":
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


def next_publish_time(state, platform, now_mode=False, start_date=None):
    now = datetime.now(ET)
    today = datetime.now(ET).date()

    if now_mode:
        slot_hour = 17
        if start_date:
            base_date = datetime.fromisoformat(start_date).date()
        else:
            base_date = today
        latest_dt = _latest_scheduled_dt(state, platform)
        candidate_dt = datetime.combine(base_date, time(slot_hour, UPLOAD_MINUTE), tzinfo=ET)
        if candidate_dt <= now and base_date == today:
            candidate_dt = datetime.combine(base_date + timedelta(days=1), time(slot_hour, UPLOAD_MINUTE), tzinfo=ET)
        if latest_dt is not None:
            while candidate_dt <= latest_dt:
                candidate_dt = candidate_dt + timedelta(days=1)
        return candidate_dt.isoformat()

    slots = lambda d: [datetime.combine(d, time(h, UPLOAD_MINUTE), tzinfo=ET) for h in UPLOAD_HOURS]

    latest_dt = _latest_scheduled_dt(state, platform)

    if latest_dt is not None:
        base_date = max(today, latest_dt.date())
        future_slots = [s for s in slots(base_date) if s > latest_dt]
        if future_slots:
            candidate = min(future_slots)
        else:
            candidate = slots(base_date + timedelta(days=1))[0]
    else:
        today_slots = slots(today)
        future_today = [s for s in today_slots if s > now]
        if future_today:
            candidate = min(future_today)
        else:
            candidate = slots(today + timedelta(days=1))[0]

    return candidate.isoformat()


def is_uploaded(state, clip_path, platform):
    target = os.path.abspath(clip_path)
    for item in state:
        if (
            os.path.abspath(item.get("clip", "")) == target
            and item.get("platform") == platform
            and item.get("status") == "success"
        ):
            return True
    return False


def record_upload(state, clip_path, platform, video_id, scheduled_for, status="success"):
    state.append({
        "clip": clip_path,
        "platform": platform,
        "video_id": video_id,
        "status": status,
        "scheduled_for": scheduled_for,
    })
    return state


def _is_yt_upload_limit_error(exc):
    msg = str(exc)
    return "uploadLimitExceeded" in msg or "exceeded the number of videos they may upload" in msg


def _wait_ig_container(container_id, timeout_sec=120, poll_sec=3):
    import requests
    url = f"https://graph.facebook.com/{META_API_VERSION}/{container_id}"
    deadline = pytime.monotonic() + timeout_sec
    while pytime.monotonic() < deadline:
        resp = requests.get(url, params={
            "fields": "status_code",
            "access_token": META_PAGE_TOKEN,
        })
        data = resp.json()
        code = data.get("status_code")
        if code == "FINISHED":
            return True, None
        if code == "ERROR":
            return False, data
        pytime.sleep(poll_sec)
    return False, {"error": "container processing timed out"}


def _publish_ig_reel(clip_path, caption):
    import requests
    text = caption or default_title(clip_path)

    # Upload to 0x0.st to get a public URL for IG processing.
    import subprocess, json
    up = subprocess.run(
        ["curl", "-s", "-F", f"file=@{clip_path}", "https://tmpfiles.org/api/v1/upload"],
        capture_output=True, text=True,
    )
    try:
        data = json.loads(up.stdout)
        page_url = data["data"]["url"]
    except Exception:
        return "", {"stage": "tmpfiles", "detail": up.stdout or up.stderr}
    video_url = page_url.replace("https://tmpfiles.org/", "https://tmpfiles.org/dl/")

    init_url = f"https://graph.facebook.com/{META_API_VERSION}/{IG_ACCOUNT_ID}/media"
    init_resp = requests.post(init_url, data={
        "access_token": META_PAGE_TOKEN,
        "media_type": "REELS",
        "video_url": video_url,
        "caption": text,
    })
    init_data = init_resp.json()
    container_id = init_data.get("id", "")
    if not container_id:
        return "", {"stage": "container", "detail": init_data}

    ready, err = _wait_ig_container(container_id, timeout_sec=600)
    if not ready:
        return "", {"stage": "processing", "detail": err}

    pub_url = f"https://graph.facebook.com/{META_API_VERSION}/{IG_ACCOUNT_ID}/media_publish"
    pub_resp = requests.post(pub_url, data={
        "access_token": META_PAGE_TOKEN,
        "creation_id": container_id,
    })
    pub_data = pub_resp.json()
    media_id = pub_data.get("id", "")
    if not media_id:
        return "", {"stage": "media_publish", "detail": pub_data}
    return media_id, None


def schedule_youtube(clip_path, title=None, tags=None, description=None, now=False, start_date=None):
    if not os.path.exists(YT_CLIENT_SECRET):
        log("WARN", f"[youtube] client secret not found at {YT_CLIENT_SECRET}, skipping.")
        return load_state()
    state = load_state()
    if is_uploaded(state, clip_path, "youtube"):
        log("INFO", f"[youtube] already scheduled: {short_path(clip_path)}")
        return state
    scheduled_for = next_publish_time(state, "youtube", now_mode=now, start_date=start_date)

    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError, ResumableUploadError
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
        title = default_title(clip_path)
    if not tags:
        tags = ["podcast", "shorts"]
    body = {
        "snippet": {
            "title": title,
            "description": description or title or "",
            "categoryId": "24"
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": scheduled_for
        }
    }
    media = MediaFileUpload(clip_path, mimetype="video/mp4", resumable=True)
    try:
        response = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    except (ResumableUploadError, HttpError) as exc:
        if _is_yt_upload_limit_error(exc):
            log("ERROR", f"[youtube] upload limit reached for {short_path(clip_path)}: {exc}")
        else:
            log("WARN", f"[youtube] upload failed for {short_path(clip_path)}: {exc}")
        state = record_upload(state, clip_path, "youtube", "", None, status="failed")
        save_state(state)
        return state

    video_id = response["id"]
    state = record_upload(state, clip_path, "youtube", video_id, scheduled_for, status="success")
    save_state(state)
    _dt = datetime.fromisoformat(scheduled_for)
    log("INFO", f"[youtube] scheduled {os.path.basename(clip_path)} -> {_dt.strftime('%b %d, %Y %I:%M %p %Z')}")
    return state


def schedule_meta(clip_path, caption=None, tags=None, ig_video_url=None, now=False, start_date=None):
    if not META_PAGE_TOKEN:
        log("WARN", "[meta] META_PAGE_TOKEN not set, skipping.")
        return load_state()
    state = load_state()
    need_fb = not is_uploaded(state, clip_path, "meta")
    need_ig = False  # Instagram upload disabled
    if not need_fb and not need_ig:
        log("INFO", f"[meta] already scheduled: {short_path(clip_path)}")
        return state

    import requests
    text = caption or default_title(clip_path)

    if need_fb:
        scheduled_for = next_publish_time(state, "meta", now_mode=now, start_date=start_date)
        publish_dt = datetime.fromisoformat(scheduled_for)
        min_dt = datetime.now(ET) + timedelta(minutes=15)
        if publish_dt < min_dt:
            publish_dt = min_dt
            scheduled_for = publish_dt.isoformat()
        publish_ts = int(publish_dt.timestamp())

        fb_url = f"https://graph.facebook.com/{META_API_VERSION}/me/videos"
        with open(clip_path, "rb") as video_file:
            fb_resp = requests.post(fb_url, data={
                "access_token": META_PAGE_TOKEN,
                "description": text,
                "published": "false",
                "scheduled_publish_time": publish_ts,
                "crosspost_to_instagram": "true"
            }, files={"file": video_file})
        fb_data = fb_resp.json()
        fb_id = fb_data.get("id", "")
        if fb_id:
            video_id = f"fb:{fb_id}"
            state = record_upload(state, clip_path, "meta", video_id, scheduled_for, status="success")
            save_state(state)
            _dt = datetime.fromisoformat(scheduled_for)
            log("INFO", f"[meta] scheduled {os.path.basename(clip_path)} -> {_dt.strftime('%b %d, %Y %I:%M %p %Z')}")
        else:
            log("WARN", f"[meta] fb upload failed: {fb_data}")
            state = record_upload(state, clip_path, "meta", "", None, status="failed")
            save_state(state)
            log("WARN", f"[meta] upload failed for {short_path(clip_path)}; recorded as failed")

    if need_ig:
        ig_id, ig_err = _publish_ig_reel(clip_path, text)
        if ig_id:
            state = record_upload(state, clip_path, "instagram", ig_id, None, status="success")
            save_state(state)
            log("INFO", f"[meta] published ig reel {os.path.basename(clip_path)}")
        else:
            log("WARN", f"[meta] ig upload failed: {ig_err}")
            state = record_upload(state, clip_path, "instagram", "", None, status="failed")
            save_state(state)

    return state
