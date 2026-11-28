import json
import os
import time as pytime
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

from clipper.utils import log, short_path, default_title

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
        return []
    with open(STATE_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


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


def _latest_scheduled_dt(state, platform):
    latest = None
    for item in state:
        if item.get("platform") != platform or item.get("status") != "success":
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


def next_publish_time(state, platform, now_mode=False):
    now = datetime.now(ET)
    today = _effective_today()

    if now_mode:
        latest_dt = _latest_scheduled_dt(state, platform)
        if latest_dt is not None:
            base_date = max(today, (latest_dt + timedelta(days=1)).date())
        else:
            base_date = today
        candidate = datetime.combine(base_date, time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)
        if latest_dt is None and now >= candidate:
            candidate = datetime.combine(today + timedelta(days=1), time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)
        return candidate.isoformat()

    latest_dt = _latest_scheduled_dt(state, platform)

    if latest_dt is not None:
        base_date = max(today, (latest_dt + timedelta(days=1)).date())
        candidate = datetime.combine(base_date, time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)
    else:
        candidate = datetime.combine(today, time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)
        if now >= candidate:
            candidate = datetime.combine(today + timedelta(days=1), time(UPLOAD_HOUR, UPLOAD_MINUTE), tzinfo=ET)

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
    file_size = os.path.getsize(clip_path)
    text = caption or default_title(clip_path)

    init_url = f"https://graph.facebook.com/{META_API_VERSION}/{IG_ACCOUNT_ID}/media"
    init_resp = requests.post(init_url, data={
        "access_token": META_PAGE_TOKEN,
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": text,
    })
    init_data = init_resp.json()
    container_id = init_data.get("id", "")
    # Meta may return a session uri; fall back to the standard ig-api-upload endpoint.
    upload_uri = init_data.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{META_API_VERSION}/{container_id}"
    if not container_id:
        return "", init_data

    with open(clip_path, "rb") as f:
        payload = f.read()

    up_resp = requests.post(
        upload_uri,
        headers={
            "Authorization": f"Bearer {META_PAGE_TOKEN}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        },
        data=payload,
    )
    if not up_resp.ok:
        try:
            err_body = up_resp.json()
        except ValueError:
            err_body = up_resp.text
        return "", {"stage": "rupload", "detail": err_body}

    ready, err = _wait_ig_container(container_id)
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


def schedule_youtube(clip_path, title=None, tags=None, now=False):
    if not os.path.exists(YT_CLIENT_SECRET):
        log("WARN", f"[youtube] client secret not found at {YT_CLIENT_SECRET}, skipping.")
        return load_state()
    state = load_state()
    if is_uploaded(state, clip_path, "youtube"):
        log("INFO", f"[youtube] already scheduled: {short_path(clip_path)}")
        return state
    scheduled_for = next_publish_time(state, "youtube", now_mode=now)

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
    log("INFO", f"[youtube] scheduled {short_path(clip_path)} -> {scheduled_for} (id={video_id})")
    return state


def schedule_meta(clip_path, caption=None, tags=None, ig_video_url=None, now=False):
    if not META_PAGE_TOKEN:
        log("WARN", "[meta] META_PAGE_TOKEN not set, skipping.")
        return load_state()
    state = load_state()
    need_fb = not is_uploaded(state, clip_path, "meta")
    need_ig = bool(IG_ACCOUNT_ID) and not is_uploaded(state, clip_path, "instagram")
    if not need_fb and not need_ig:
        log("INFO", f"[meta] already scheduled: {short_path(clip_path)}")
        return state

    import requests
    text = caption or default_title(clip_path)

    if need_fb:
        scheduled_for = next_publish_time(state, "meta", now_mode=now)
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
                "scheduled_publish_time": publish_ts
            }, files={"file": video_file})
        fb_data = fb_resp.json()
        fb_id = fb_data.get("id", "")
        if fb_id:
            video_id = f"fb:{fb_id}"
            state = record_upload(state, clip_path, "meta", video_id, scheduled_for, status="success")
            save_state(state)
            log("INFO", f"[meta] scheduled {short_path(clip_path)} -> {scheduled_for} (id={video_id})")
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
            log("INFO", f"[meta] published ig reel {short_path(clip_path)} (id={ig_id})")
        else:
            log("WARN", f"[meta] ig upload failed: {ig_err}")
            state = record_upload(state, clip_path, "instagram", "", None, status="failed")
            save_state(state)

    return state
