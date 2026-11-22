import argparse
import json
import os
import random
import sys

from clipper.config import OUTPUT_DIR, BACKGROUND_DIR
from clipper.io import load_transcript_file
from clipper.transcriber import transcribe_video
from clipper.clip import render_single_clip
from clipper.utils import log


def parse_args():
    p = argparse.ArgumentParser(description="Generate vertical short clip from podcast + background video (fully offline).")
    p.add_argument("--input", required=False, help="Path to source podcast/video file")
    p.add_argument("--bg", help="Path to background gameplay video (only needed when rendering a clip)")
    p.add_argument("--test", type=float, help="Render first N seconds directly, for quick testing", default=None)
    p.add_argument("--clip", type=str, help='Clip range as "start end" in seconds, e.g. --clip "155.16 188.46"', default=None)
    p.add_argument("--font-dir", help="Directory containing custom font file(s)")
    p.add_argument("--hook", type=str, help="Headline text shown top-center for the whole clip", default=None)
    return p.parse_args()


def main():
    args = parse_args()
    input_video = args.input
    if not input_video and os.path.exists("batch.json"):
        with open("batch.json", "r", encoding="utf-8") as f:
            bd = json.load(f)
        if isinstance(bd, list) and bd:
            input_video = bd[0].get("input")
    background_video = args.bg
    render_mode = args.clip is not None or args.test is not None

    def resolve_background(path):
        if not path:
            return None
        if os.path.exists(path):
            return path
        candidate = os.path.join(BACKGROUND_DIR, path)
        if os.path.exists(candidate):
            return candidate
        return None

    background_video = resolve_background(background_video)

    def pick_random_background():
        if not os.path.isdir(BACKGROUND_DIR):
            return None
        candidates = []
        for name in sorted(os.listdir(BACKGROUND_DIR)):
            if name.lower().endswith((".mp4", ".mov", ".mkv", ".avi", ".webm")):
                candidates.append(os.path.join(BACKGROUND_DIR, name))
        if not candidates:
            return None
        return random.choice(candidates)

    if background_video is None:
        log("INFO", "No --bg given; a random background will be selected for each clip.")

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
                if entry.get("input") == input_video or os.path.abspath(entry.get("input","")) == os.path.abspath(input_video):
                    items = entry.get("batch", [])
                    batch_clips = []
                    for item in items:
                        if "start_time" not in item or "end_time" not in item:
                            continue
                        batch_clips.append((
                            float(item["start_time"]),
                            float(item["end_time"]),
                            (item.get("hook") or "").strip() or None
                        ))
                    break
        if batch_clips:
            render_mode = True
            log("INFO", f"Loaded {len(batch_clips)} clip(s) from batch file: {batch_file}")

    if render_mode:
        if background_video and not os.path.exists(background_video):
            log("ERROR", f"Background file '{background_video}' not found.")
            sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    base_name = os.path.splitext(os.path.basename(input_video))[0]
    default_transcript_path = os.path.join(OUTPUT_DIR, f"{base_name}.txt")
    transcript_file = os.path.join("./input", f"{base_name}.txt")
    word_transcript_file = os.path.join("./input", f"{base_name}.json")

    try:
        test_duration = args.test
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

        load_max_duration = test_duration if (manual_start is None and batch_clips is None) else None

         # Auto-detect cached transcripts
        if os.path.exists(transcript_file) and os.path.exists(word_transcript_file):
            log("INFO", f"Found existing transcript: {transcript_file}")
            log("INFO", "Loading cached transcript...")

            transcript = load_transcript_file(transcript_file, load_max_duration)

            with open(word_transcript_file, "r", encoding="utf-8") as f:
                word_data = json.load(f)

            log("INFO", f"Loaded {len(transcript)} transcript segments, {len(word_data)} words.")

        else:
            log("INFO", "Transcript cache not found. Starting transcription...")

            transcript, word_data = transcribe_video(
                input_video,
                max_duration=load_max_duration
            )

            # Save transcript TXT
            with open(transcript_file, "w", encoding="utf-8") as f:
                for item in transcript:
                    f.write(
                        f"[{item['start']:.2f} - {item['end']:.2f}] {item['text']}\n"
                    )

            # Save word-level JSON
            with open(word_transcript_file, "w", encoding="utf-8") as f:
                json.dump(word_data, f, ensure_ascii=False, indent=2)

            log("INFO", f"Transcript saved to: {transcript_file}")
            log("INFO", f"Word transcript saved to: {word_transcript_file}")

        if not render_mode:
            log("INFO", "Transcribe-only run complete.")
            return

        font_dir = args.font_dir

        if batch_clips is not None:
            log("INFO", f"Rendering {len(batch_clips)} clip(s) from batch...")
            outputs = []
            for i, (s, e, h) in enumerate(batch_clips, start=1):
                clip_bg = background_video or pick_random_background()
                if not clip_bg:
                    log("ERROR", f"No background video found in {BACKGROUND_DIR}. Add a video to input/background/ or pass --bg.")
                    sys.exit(1)
                log("INFO", f"[{i}/{len(batch_clips)}] Rendering {s:.2f}s - {e:.2f}s (hook: {h!r}) bg: {clip_bg}")
                out = render_single_clip(input_video, clip_bg, base_name, word_data, s, e, h, font_dir)
                outputs.append(out)
            log("INFO", f"Batch complete. {len(outputs)} clip(s) rendered.")
            return

        if manual_start is not None:
            log("INFO", f"Rendering clip {manual_start}s to {manual_end}s")
            start_time = manual_start
            end_time = manual_end
        else:
            log("INFO", f"Test mode: rendering first {test_duration}s")
            start_time = 0.0
            end_time = test_duration

        hook_text = args.hook if args.hook else None
        clip_bg = background_video or pick_random_background()
        if not clip_bg:
            log("ERROR", f"No background video found in {BACKGROUND_DIR}. Add a video to input/background/ or pass --bg.")
            sys.exit(1)
        render_single_clip(input_video, clip_bg, base_name, word_data, start_time, end_time, hook_text, font_dir)
    except Exception as err:
        log("ERROR", f"Pipeline execution failed: {err}")
        sys.exit(1)


if __name__ == "__main__":
    main()
