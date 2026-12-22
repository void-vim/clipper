import argparse
import os
import sys

from clipper.config import OUTPUT_DIR
from clipper.uploader import schedule_youtube, schedule_meta
from clipper.utils import log, short_path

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
    out = []
    for c in _scan_output_clips():
        sidecar = os.path.splitext(c)[0] + ".json"
        desc = None
        if os.path.exists(sidecar):
            try:
                import json
                with open(sidecar) as f:
                    data = json.load(f)
                desc = data.get("desc")
            except Exception:
                pass
        out.append((c, None, desc))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", nargs="?", const=True, default=None)
    args = parser.parse_args()

    clips = _load_upload_list()
    if not clips:
        log("INFO", "No clips found to upload.")
        return

    log("INFO", f"Found {len(clips)} clip(s) to schedule.")
    for clip_path, title, desc in clips:
        if not os.path.exists(clip_path):
            log("WARN", f"Clip not found, skipping: {short_path(clip_path)}")
            continue
        now_flag = args.date is not None
        start_date = args.date if isinstance(args.date, str) else None
        yt_kwargs = {}
        if desc:
            yt_kwargs["description"] = desc
        schedule_youtube(clip_path, title=title, now=now_flag, start_date=start_date, **yt_kwargs)
        schedule_meta(clip_path, caption=desc, now=now_flag, start_date=start_date)

    log("INFO", "Upload scheduling complete.")


if __name__ == "__main__":
    main()
