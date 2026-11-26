import argparse
import json
import os
import sys
import tempfile
import time

from clipper.config import OUTPUT_DIR
from clipper.io import load_transcript_file
from clipper.renderer import render_thumbnail
from clipper.subtitle import create_hook_ass_file
from clipper.transcriber import transcribe_video
from clipper.clip import render_single_clip
from clipper.uploader import schedule_youtube, schedule_meta
from clipper.utils import log


def _scan_output_clips():
    """Return sorted list of .mp4 under OUTPUT_DIR."""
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

    log("INFO", f"Thumbnail saved to: {thumb_out}")


def parse_args():
    p = argparse.ArgumentParser(description="Generate vertical short clip from podcast (fully offline).")
    p.add_argument("--input", required=False, help="Path to source podcast/video file")
    p.add_argument("--clip", type=str, help='Clip range as "start end" in seconds, e.g. --clip "155.16 188.46"', default=None)
    p.add_argument("--hook", type=str, help="Headline text shown top-center for the whole clip", default=None)
    p.add_argument("--thumb-bottom", type=float, help="Timestamp in seconds for bottom thumbnail frame", default=None)
    p.add_argument("--upload", action="store_true", help="Schedule rendered clips to YouTube and Meta at 08:00 AM ET")
    p.add_argument( "--mode", choices=["normal", "streamer"], default="normal", help="Rendering layout mode")
    p.add_argument( "--facecam-crop", type=float, nargs=4, metavar=("X", "Y", "W", "H"), help="Normalized facecam crop coordinates (0.0-1.0)")
    return p.parse_args()


def main():
    args = parse_args()
    if args.mode == "streamer":
        if not args.facecam_crop:
            log("ERROR", "Streamer mode requires --facecam-crop X Y W H")
            sys.exit(1)

        x, y, w, h = args.facecam_crop

        if (
            x < 0 or y < 0 or w <= 0 or h <= 0
            or x + w > 1 or y + h > 1
        ):
            log("ERROR", "Invalid facecam crop coordinates.")
            sys.exit(1)

        facecam_crop = {
            "x": x,
            "y": y,
            "width": w,
            "height": h,
        }
    else:
        facecam_crop = None

    input_video = args.input
    if not input_video and os.path.exists("batch.json"):
        with open("batch.json", "r", encoding="utf-8") as f:
            bd = json.load(f)
        if isinstance(bd, list) and bd:
            input_video = bd[0].get("input")

    render_mode = args.clip is not None

    if not os.path.exists(input_video):
        log("ERROR", f"Input file '{input_video}' not found.")
        sys.exit(1)

    batch_clips = None
    batch_file = "batch.json"
    if os.path.exists(batch_file):
        with open(batch_file, "r", encoding="utf-8") as f:
            batch_data = json.load(f)
        if isinstance(batch_data, list):
            for entry in batch_data:
                if entry.get("input") == input_video or os.path.abspath(entry.get("input", "")) == os.path.abspath(input_video):
                    items = entry.get("batch", [])
                    batch_clips = []
                    for item in items:
                        if "start_time" not in item or "end_time" not in item:
                            continue
                        thumb_bot = (
                            float(item["thumb_bottom_time"])
                            if item.get("thumb_bottom_time") is not None
                            else float(item["end_time"])
                        )
                        batch_clips.append((
                            float(item["start_time"]),
                            float(item["end_time"]),
                            (item.get("hook") or "").strip() or None,
                            thumb_bot,
                        ))
                    break
        if batch_clips:
            render_mode = True

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    outputs = []

    base_name = os.path.splitext(os.path.basename(input_video))[0]
    default_transcript_path = os.path.join(OUTPUT_DIR, f"{base_name}.txt")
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

        else:
            transcript, word_data = transcribe_video(
                input_video
            )

            with open(transcript_file, "w", encoding="utf-8") as f:
                for item in transcript:
                    f.write(
                        f"[{item['start']:.2f} - {item['end']:.2f}] {item['text']}\n"
                    )

            with open(word_transcript_file, "w", encoding="utf-8") as f:
                json.dump(word_data, f, ensure_ascii=False, indent=2)

            log("INFO", f"Transcript saved to: {transcript_file}")
            log("INFO", f"Word transcript saved to: {word_transcript_file}")

        if not render_mode:
            log("INFO", "Transcribe-only run complete.")
            if args.upload:
                for clip_path in _scan_output_clips():
                    schedule_youtube(clip_path)
                    schedule_meta(clip_path)
            return

        if batch_clips is not None:
            log("INFO", f"Rendering {len(batch_clips)} clip(s) from batch...")
            batch_mode = entry.get("mode", "normal")
            batch_facecam_crop = entry.get("facecam_crop")
            for i, (s, e, h, bot_t) in enumerate(batch_clips, start=1):
                log("INFO", f"[{i}/{len(batch_clips)}] Rendering {s:.2f}s - {e:.2f}s (hook: {h!r})")
                out = render_single_clip(
                    input_video,
                    base_name,
                    word_data,
                    s,
                    e,
                    h,
                    mode=batch_mode,
                    facecam_crop=batch_facecam_crop,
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
                outputs.append(out)
                if i < len(batch_clips):
                    log("INFO", "Waiting 5s before next clip...")
                    time.sleep(5)
            log("INFO", f"Batch complete. {len(outputs)} clip(s) rendered.")
            if args.upload:
                for out in outputs:
                    schedule_youtube(out)
                    schedule_meta(out)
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
            mode=args.mode,
            facecam_crop=facecam_crop,
        )
        _render_clip_thumbnail(
            input_video,
            out,
            start_time,
            bot_t,
            hook_text=hook_text,
            mode=args.mode,
            facecam_crop=facecam_crop,
        )
        outputs.append(out)
        log("INFO", f"Render complete: {out}")
    except Exception as err:
        log("ERROR", f"Pipeline execution failed: {err}")
        sys.exit(1)

    if args.upload:
        for out in outputs:
            schedule_youtube(out)
            schedule_meta(out)


if __name__ == "__main__":
    main()
