import json
import os
import sys

from clipper.config import OUTPUT_DIR
from clipper.uploader import schedule_youtube, schedule_meta
from clipper.utils import log,short_path

UPLOAD_FILE = "upload.json"



def _scan_output_clips():
    clips = []
    if not os.path.isdir(OUTPUT_DIR):
        return clips
    for root, _, files in os.walk(OUTPUT_DIR):
        for fname in files:
            if fname.lower().endswith(".mp4"):
                clips.append(os.path.join(root, fname))
    return sorted(clips)


def _load_upload_list():
    """Return list of (clip_path, title, tags) from upload.json or scan output/."""
    if os.path.exists(UPLOAD_FILE):
        with open(UPLOAD_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            result = []
            for item in data:
                if isinstance(item, str):
                    result.append((item, None, None))
                elif isinstance(item, dict):
                    result.append((item.get("clip"), item.get("title"), item.get("tags")))
            return result
    return [(c, None, None) for c in _scan_output_clips()]


def main():
    clips = _load_upload_list()
    if not clips:
        log("INFO", "No clips found to upload.")
        return

    log("INFO", f"Found {len(clips)} clip(s) to schedule.")
    for clip_path, title, tags in clips:
        if not os.path.exists(clip_path):
            log("WARN", f"Clip not found, skipping: {short_path(clip_path)}")
            continue
        schedule_youtube(clip_path, title=title, tags=tags)
        schedule_meta(clip_path, caption=title, tags=tags)

    log("INFO", "Upload scheduling complete.")


if __name__ == "__main__":
    main()
