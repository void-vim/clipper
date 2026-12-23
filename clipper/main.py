import argparse
import json
import os
import re
import sys
import tempfile
import time

from clipper.clip import render_single_clip
from clipper.config import OUTPUT_DIR
from clipper.io import load_transcript_file, parse_srt_file
from clipper.renderer import render_thumbnail, prepend_thumbnail_to_video
from clipper.subtitle import create_hook_ass_file
from clipper.uploader import schedule_meta, schedule_youtube
from clipper.utils import log, short_path, detect_facecam_crop, parse_time_to_seconds


def _load_json_with_comments(path: str):
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    # Strip // comments outside strings so json.load accepts annotated batch.json files.
    cleaned = re.sub(r"(?m)^\s*//.*$", "", raw)
    return json.loads(cleaned)


def _scan_output_clips():
    clips = []
    if not os.path.isdir(OUTPUT_DIR):
        return clips
    for root, _, files in os.walk(OUTPUT_DIR):
        for fname in files:
            if fname.lower().endswith(".mp4"):
                clips.append(os.path.join(root, fname))
    return sorted(clips)


def _thumbnail_path_for(clip_path: str) -> str:
    base, _ = os.path.splitext(clip_path)
    return f"{base}_thumb.png"


def _render_clip_thumbnail(
    input_video: str,
    clip_out: str,
    top_start: float,
    bottom_start: float,
    hook_text: str = None,
    mode: str = "normal",
    facecam_crop: dict = None,
):
    thumb_out = _thumbnail_path_for(clip_out)
    hook_ass_path = None

    if hook_text:
        fd, hook_ass_path = tempfile.mkstemp(suffix=".ass")
        os.close(fd)
        create_hook_ass_file(hook_text, hook_ass_path)

    try:
        render_thumbnail(
            input_vid=input_video,
            top_start=top_start,
            bottom_start=bottom_start,
            out_img=thumb_out,
            hook_ass_file=hook_ass_path,
            mode=mode,
            facecam_crop=facecam_crop,
        )
    finally:
        if hook_ass_path and os.path.exists(hook_ass_path):
            os.remove(hook_ass_path)

    log("INFO", f"Thumbnail saved to: {short_path(thumb_out)}")


def _validate_crop_dict(crop):
    if not isinstance(crop, dict):
        raise ValueError("Streamer mode requires facecam_crop object.")

    required = ("x", "y", "width", "height")
    if not all(key in crop for key in required):
        raise ValueError("facecam_crop must contain x, y, width, height.")

    try:
        x = float(crop["x"])
        y = float(crop["y"])
        w = float(crop["width"])
        h = float(crop["height"])
    except (TypeError, ValueError) as exc:
        raise ValueError("facecam_crop values must be numeric.") from exc

    if x < 0.0 or y < 0.0 or x >= 1.0 or y >= 1.0 or w <= 0.0 or h <= 0.0:
        raise ValueError(
            f"Facecam coordinates must fit inside the source video (0.0-1.0), got: {crop}"
        )

    w = min(w, 1.0 - x)
    h = min(h, 1.0 - y)

    if w <= 0.0 or h <= 0.0:
        raise ValueError(
            f"Facecam coordinates must fit inside the source video (0.0-1.0), got: {crop}"
        )

    return {"x": x, "y": y, "width": w, "height": h}


def parse_args():
    p = argparse.ArgumentParser(description="Generate vertical short clip from podcast (fully offline).")
    p.add_argument("--input", required=False, help="Path to source podcast/video file")
    p.add_argument("--clip", type=str, help='Clip range as "start end" in seconds, e.g. --clip "155.16 188.46"', default=None)
    p.add_argument("--hook", type=str, help="Headline text shown top-center for the whole clip", default=None)
    p.add_argument("--upload", action="store_true", help="Schedule rendered clips to YouTube and Meta at 08:00 AM ET")
    p.add_argument("--now", action="store_true", help="Schedule for today (or tomorrow if time passed) instead of usual queue")
    p.add_argument("--mode", type=str, default="normal", help="Rendering layout mode: normal (default, no zoom), streamer, portrait, or normal:N for an optional zoom percent (e.g. normal:50)")
    p.add_argument("--skip-transcribe", action="store_true", help="Skip transcription (use cached transcript, or render without subtitles)")
    p.add_argument("--facecam-crop", type=float, nargs=4, metavar=("X", "Y", "W", "H"), help="Normalized facecam crop coordinates (0.0-1.0)")
    p.add_argument("--banner", type=str, default=None, help="Path to optional banner image for normal mode")
    p.add_argument("--watermark", type=str, default=None, help="Path to optional watermark media (image/mp4)")
    return p.parse_args()


def main():
    args = parse_args()
    cli_mode = (args.mode or "normal").strip().lower()

    cli_auto_detect_face = False
    if cli_mode == "streamer":
        if args.facecam_crop:
            x, y, w, h = args.facecam_crop
            try:
                cli_facecam_crop = _validate_crop_dict({"x": x, "y": y, "width": w, "height": h})
            except ValueError as err:
                log("ERROR", str(err))
                sys.exit(1)
        else:
            cli_facecam_crop = None
            cli_auto_detect_face = True
    else:
        cli_facecam_crop = None

    input_video = args.input
    batch_data = None
    batch_file = os.path.join("./input", "_batch.json")
    if os.path.exists(batch_file):
        batch_data = _load_json_with_comments(batch_file)
        if not input_video and isinstance(batch_data, list) and batch_data:
            input_video = batch_data[0].get("input")

    if not input_video:
        log("ERROR", "No input video provided. Use --input or provide batch.json.")
        sys.exit(1)

    render_mode = args.clip is not None

    if not os.path.exists(input_video):
        batch_dir = os.path.dirname(batch_file)
        candidate = os.path.join(batch_dir, os.path.basename(input_video))
        if os.path.exists(candidate):
            input_video = candidate

    if cli_auto_detect_face:
        log("INFO", "Auto-detecting streamer facecam crop...")
        detected = detect_facecam_crop(input_video)
        if detected is None:
            log("ERROR", "Auto face detection failed. Provide --facecam-crop.")
            sys.exit(1)
        cli_facecam_crop = _validate_crop_dict(detected)

    batch_clips = None
    matched_entry = None
    if isinstance(batch_data, list):
        for item_entry in batch_data:
            entry_input = item_entry.get("input")
            if entry_input == input_video or (
                entry_input and os.path.abspath(entry_input) == os.path.abspath(input_video)
            ):
                matched_entry = item_entry
                entry_banner = item_entry.get("banner")
                entry_watermark = item_entry.get("watermark")
                items = item_entry.get("batch", [])
                batch_clips = []
                for item in items:
                    if "start_time" not in item or "end_time" not in item:
                        continue
                    try:
                        start_sec = parse_time_to_seconds(item["start_time"])
                        end_sec = parse_time_to_seconds(item["end_time"])
                    except ValueError:
                        log("ERROR", f"Invalid start_time/end_time for item {item!r}. Use seconds (920) or HH:MM (15:20) or HH:MM:SS (15:20:30).")
                        sys.exit(1)
                    if end_sec <= start_sec:
                        log("ERROR", f"end_time must be greater than start_time in item {item!r}. Got start={start_sec}, end={end_sec}.")
                        sys.exit(1)
                    thumb_bot = (
                        parse_time_to_seconds(item["thumb_bottom_time"])
                        if item.get("thumb_bottom_time") is not None
                        else end_sec
                    )
                    clip_banner = item.get("banner") or entry_banner or args.banner
                    clip_watermark = item.get("watermark") or entry_watermark or args.watermark
                    batch_clips.append((
                        start_sec,
                        end_sec,
                        (item.get("hook") or "").strip() or None,
                        thumb_bot,
                        clip_banner,
                        clip_watermark,
                        (item.get("desc") or "").strip() or None,
                    ))
                break
        if batch_clips:
            render_mode = True

    skip_transcribe = args.skip_transcribe or (
        matched_entry is not None and matched_entry.get("transcribe") is False
    )

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    outputs = []

    base_name = os.path.splitext(os.path.basename(input_video))[0]
    raw_transcript_file = os.path.join("./input", f"{base_name}.srt")
    transcript_file = os.path.join("./input", f"{base_name}.txt")
    word_transcript_file = os.path.join("./input", f"{base_name}.json")

    try:
        manual_start = None
        manual_end = None

        if args.clip is not None:
            parts = args.clip.split()
            if len(parts) != 2:
                log("ERROR", f'--clip must be "start end", e.g. --clip "155.16 188.46". Got: {args.clip!r}')
                sys.exit(1)
            try:
                manual_start = float(parts[0])
                manual_end = float(parts[1])
            except ValueError:
                log("ERROR", f'--clip values must be numbers, e.g. --clip "155.16 188.46". Got: {args.clip!r}')
                sys.exit(1)
            if manual_end <= manual_start:
                log("ERROR", f"--clip end ({manual_end}) must be greater than start ({manual_start}).")
                sys.exit(1)

        if os.path.exists(transcript_file) and os.path.exists(word_transcript_file):
            log("INFO", f"Found existing transcript: {transcript_file}")
            transcript = load_transcript_file(transcript_file)
            with open(word_transcript_file, "r", encoding="utf-8") as f:
                word_data = json.load(f)
        elif os.path.exists(raw_transcript_file):
            log("INFO", f"Found raw YouTube transcript: {raw_transcript_file}")
            with open(raw_transcript_file, "r", encoding="utf-8") as f:
                raw_text = f.read()
            transcript, word_data = parse_srt_file(raw_transcript_file)
            with open(transcript_file, "w", encoding="utf-8") as f:
                for item in transcript:
                    f.write(f"[{item['start']:.2f} - {item['end']:.2f}] {item['text']}\n")
            with open(word_transcript_file, "w", encoding="utf-8") as f:
                json.dump(word_data, f, ensure_ascii=False, indent=2)
            log("INFO", f"Transcript saved to: {transcript_file}")
            log("INFO", f"Word transcript saved to: {word_transcript_file}")
        elif skip_transcribe:
            log("WARN", "Transcription skipped: rendering without subtitles.")
            transcript, word_data = [], []
        else:
            from clipper.transcriber import transcribe_video

            transcript, word_data = transcribe_video(input_video)
            with open(transcript_file, "w", encoding="utf-8") as f:
                for item in transcript:
                    f.write(f"[{item['start']:.2f} - {item['end']:.2f}] {item['text']}\n")
            with open(word_transcript_file, "w", encoding="utf-8") as f:
                json.dump(word_data, f, ensure_ascii=False, indent=2)
            log("INFO", f"Transcript saved to: {transcript_file}")
            log("INFO", f"Word transcript saved to: {word_transcript_file}")

        if not render_mode:
            log("INFO", "Transcribe-only run complete.")
            if args.upload:
                for clip_path in _scan_output_clips():
                    schedule_youtube(clip_path, now=args.now)
                    schedule_meta(clip_path, now=args.now)
            return

        if batch_clips is not None and matched_entry is not None:
            log("INFO", f"Rendering {len(batch_clips)} clip(s) from batch...")
            batch_mode = (matched_entry.get("mode") or cli_mode or "normal").strip().lower()
            raw_batch_crop = matched_entry.get("facecam_crop")
            if batch_mode == "streamer":
                if raw_batch_crop is None and cli_facecam_crop is None:
                    log("INFO", "Auto-detecting streamer facecam crop for batch...")
                    detected = detect_facecam_crop(input_video)
                    if detected is None:
                        log("ERROR", "Auto face detection failed. Set facecam_crop in batch.json.")
                        sys.exit(1)
                    raw_batch_crop = detected
                batch_facecam_crop = _validate_crop_dict(
                    raw_batch_crop if raw_batch_crop is not None else cli_facecam_crop
                )
            else:
                batch_facecam_crop = None

            for i, (s, e, h, bot_t, clip_banner, clip_watermark, desc) in enumerate(batch_clips, start=1):
                log("INFO", f"[{i}/{len(batch_clips)}] Rendering {s:.2f}s - {e:.2f}s \"{h}\"")
                out = render_single_clip(
                    input_video,
                    base_name,
                    word_data,
                    s,
                    e,
                    h,
                    mode=batch_mode,
                    facecam_crop=batch_facecam_crop,
                    banner_path=clip_banner,
                    watermark_path=clip_watermark,
                )
                _render_clip_thumbnail(
                    input_video,
                    out,
                    s,
                    bot_t,
                    hook_text=h,
                    mode=batch_mode,
                    facecam_crop=batch_facecam_crop,
                )
                prepend_thumbnail_to_video(out, _thumbnail_path_for(out))
                sidecar = os.path.splitext(out)[0] + ".json"
                sidecar_data = {}
                if desc:
                    sidecar_data["desc"] = desc
                with open(sidecar, "w") as f:
                    json.dump(sidecar_data, f)
                outputs.append(out)
                if i < len(batch_clips):
                    log("INFO", "Waiting 5s before next clip...")
                    time.sleep(5)
            log("INFO", f"Batch complete. {len(outputs)} clip(s) rendered.")
            if args.upload:
                for out in outputs:
                    schedule_youtube(out, now=args.now)
                    schedule_meta(out, now=args.now)
            return

        if manual_start is not None:
            log("INFO", f"Rendering clip {manual_start}s to {manual_end}s")
            start_time = manual_start
            end_time = manual_end
        else:
            log("ERROR", "No clip range specified. Use --clip to render a clip.")
            sys.exit(1)

        hook_text = args.hook if args.hook else None
        bot_t = args.thumb_bottom if args.thumb_bottom is not None else end_time
        out = render_single_clip(
            input_video, base_name, word_data,
            start_time, end_time, hook_text,
            mode=cli_mode,
            facecam_crop=cli_facecam_crop,
            banner_path=args.banner,
            watermark_path=args.watermark,
        )
        _render_clip_thumbnail(
            input_video,
            out,
            start_time,
            bot_t,
            hook_text=hook_text,
            mode=cli_mode,
            facecam_crop=cli_facecam_crop,
        )
        prepend_thumbnail_to_video(out, _thumbnail_path_for(out))
        outputs.append(out)
        log("INFO", f"Render complete: {short_path(out)}")
    except Exception as err:
        log("ERROR", f"Pipeline execution failed: {err}")
        sys.exit(1)

    if args.upload:
        for out in outputs:
            schedule_youtube(out, now=args.now)
            schedule_meta(out, now=args.now)


if __name__ == "__main__":
    main()
