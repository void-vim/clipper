#!/usr/bin/env python3
import os
import sys
import json
import argparse
import subprocess
from datetime import timedelta
from faster_whisper import WhisperModel

WHISPER_MODEL = "medium"
DEBUG = False  # when False, temp .ass file is deleted after render
WORDS_PER_CHUNK = 4  # 3-4 words visible at once
HOOK_FONTSIZE = 80
WATERMARK_TEXT = "uncookedtakes"
FONT_NAME = "Coolvetica"  # must match font's internal name, not filename
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "input", "font")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

def log(level: str, message: str):
    print(f"[{level.upper()}] {message}")

def format_ass_timestamp(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"

def escape_ass_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")

def escape_filter_path(path: str) -> str:
    # ffmpeg filtergraph syntax needs colons/backslashes escaped
    path = path.replace("\\", "/")
    path = path.replace(":", "\\:")
    return path

def escape_drawtext(text: str) -> str:
    text = text.replace("\\", "\\\\")
    text = text.replace(":", "\\:")
    text = text.replace("'", "\u2019")
    text = text.replace("%", "\\%")
    return text

def sanitize_filename(text: str) -> str:
    text = text.strip().replace(" ", "-")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")
    return "".join(c for c in text if c in allowed)

def wrap_hook_text(text: str, max_chars_per_line: int = 22) -> str:
    if len(text) <= max_chars_per_line:
        return text
    words = text.split()
    line1, line2 = [], []
    current = line1
    length = 0
    for w in words:
        if current is line1 and length + len(w) + 1 > max_chars_per_line and line1:
            current = line2
            length = 0
        current.append(w)
        length += len(w) + 1
    return " ".join(line1) + "\n" + " ".join(line2)

def transcribe_video(video_path: str, max_duration: float = None) -> tuple:
    log("INFO", f"Starting local transcription using Whisper model '{WHISPER_MODEL}'...")
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(video_path, beam_size=5, word_timestamps=True)

    transcript_data = []
    word_data = []
    for segment in segments:
        if max_duration is not None and segment.start > max_duration:
            break
        transcript_data.append({
            "start": segment.start,
            "end": segment.end,
            "text": segment.text.strip()
        })
        if segment.words:
            for w in segment.words:
                if max_duration is not None and w.start > max_duration:
                    break
                word_data.append({
                    "start": w.start,
                    "end": w.end,
                    "text": w.word.strip()
                })
    log("INFO", f"Transcribed {len(transcript_data)} segments, {len(word_data)} words.")
    return transcript_data, word_data

def create_ass_file(word_data: list, start_time: float, end_time: float, ass_path: str, hook_text: str = None):
    log("INFO", f"Writing karaoke ASS subtitle file to: {ass_path}")

    words_in_range = [
        w for w in word_data if w["end"] > start_time and w["start"] < end_time
    ]

    duration = end_time - start_time

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,{FONT_NAME},70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,3,0,5,10,10,10,1
Style: HookBox,{FONT_NAME},70,&HFFFFFF,&HFFFFFF,&HFFFFFF,&HFFFFFF,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: HookText,{FONT_NAME},{HOOK_FONTSIZE},&H00000000,&H00000000,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,8,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []

    if hook_text:
        hook_end = format_ass_timestamp(duration)
        wrapped = wrap_hook_text(hook_text)
        lines = wrapped.split("\n")
        line_count = len(lines)
        fontsize = HOOK_FONTSIZE
        char_width_ratio = 0.56  # rough avg glyph width factor for a condensed display font
        longest_line = max(lines, key=len)
        text_w_est = len(longest_line) * fontsize * char_width_ratio
        padding_x = 50
        padding_y = 45
        box_w = min(1080 - 80, text_w_est + padding_x * 2)
        line_height = fontsize * 1.4
        box_h = line_height * line_count + padding_y * 2
        box_x = (1080 - box_w) / 2
        box_y = 90

        # box drawn via ASS vector drawing, layer 0 (under text) - guaranteed to render regardless of BorderStyle support
        box_path = f"m 0 0 l {box_w:.0f} 0 l {box_w:.0f} {box_h:.0f} l 0 {box_h:.0f}"
        events.append(
            f"Dialogue: 0,0:00:00.00,{hook_end},HookBox,,0,0,0,,"
            f"{{\\an7\\pos({box_x:.0f},{box_y:.0f})\\p1}}{box_path}{{\\p0}}"
        )

        # text drawn on top, layer 1
        ass_text = escape_ass_text(wrapped).replace("\n", "\\N")
        text_x = 1080 / 2
        text_y = box_y + padding_y
        events.append(
            f"Dialogue: 1,0:00:00.00,{hook_end},HookText,,0,0,0,,"
            f"{{\\an8\\pos({text_x:.0f},{text_y:.0f})}}{ass_text}"
        )

    for i in range(0, len(words_in_range), WORDS_PER_CHUNK):
        chunk = words_in_range[i:i + WORDS_PER_CHUNK]
        if not chunk:
            continue
        for j, active_word in enumerate(chunk):
            rel_start = max(0.0, active_word["start"] - start_time)
            next_start = chunk[j + 1]["start"] if j + 1 < len(chunk) else active_word["end"]
            rel_end = max(rel_start, min(end_time - start_time, next_start - start_time))

            parts = []
            for k, w in enumerate(chunk):
                word_text = escape_ass_text(w["text"])
                if k == j:
                    # active word: yellow, bigger, bold (already bold at style level)
                    parts.append(f"{{\\c&H0000FFFF&\\fs72}}{word_text}{{\\r}}")
                else:
                    parts.append(word_text)
            line_text = " ".join(parts)

            events.append(
                f"Dialogue: 0,{format_ass_timestamp(rel_start)},{format_ass_timestamp(rel_end)},"
                f"Karaoke,,0,0,0,,{line_text}"
            )

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(events))
        f.write("\n")

def execute_ffmpeg(input_vid: str, bg_vid: str, start: float, duration: float, ass_file: str, out_file: str, fonts_dir: str = None):
    log("INFO", "Executing FFmpeg render pipeline...")

    if ass_file:
        escaped_ass = escape_filter_path(ass_file)
        if fonts_dir and os.path.isdir(fonts_dir):
            escaped_fonts_dir = escape_filter_path(fonts_dir)
            chain = f"[1:v]crop=ih*(9/16):ih,scale=1080:1920,ass={escaped_ass}:fontsdir={escaped_fonts_dir}"
        else:
            if fonts_dir:
                log("WARN", f"fonts_dir '{fonts_dir}' not found, falling back to system fonts.")
            chain = f"[1:v]crop=ih*(9/16):ih,scale=1080:1920,ass={escaped_ass}"
    else:
        chain = "[1:v]crop=ih*(9/16):ih,scale=1080:1920"

    if WATERMARK_TEXT:
        escaped_wm = escape_drawtext(WATERMARK_TEXT)
        chain += (
            f",drawtext=text='{escaped_wm}':fontcolor=white@0.6:fontsize=32:"
            "borderw=1:bordercolor=black@0.5:x=(w-tw)/2:y=(h-th)/2+100"
        )

    filter_complex = chain + "[v]"

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-t", str(duration),
        "-i", input_vid,
        "-stream_loop", "-1",
        "-ss", "0",
        "-t", str(duration),
        "-i", bg_vid,
        "-filter_complex",
        filter_complex,
        "-map", "[v]",
        "-map", "0:a",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-shortest",
        out_file
    ]

    log("DEBUG", f"FFmpeg command: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        log("ERROR", f"FFmpeg failed with exit code {result.returncode}")
        log("ERROR", result.stderr[-3000:])
        raise RuntimeError("FFmpeg render failed")
    else:
        # ffmpeg prints diagnostic info (incl font warnings) to stderr even on success
        stderr_lower = result.stderr.lower()
        if "fontselect" in stderr_lower or "glyph not found" in stderr_lower or "cannot find font" in stderr_lower:
            log("WARN", "FFmpeg reported possible font issues - check stderr:")
            for line in result.stderr.splitlines():
                if any(k in line.lower() for k in ["fontselect", "glyph", "font"]):
                    log("WARN", line)

def parse_args():
    p = argparse.ArgumentParser(description="Generate vertical short clip from podcast + background video (fully offline).")
    p.add_argument("input_video", help="Path to source podcast/video file")
    p.add_argument("background_video", nargs="?", default=None, help="Path to background gameplay video (only needed when rendering a clip)")
    p.add_argument("--transcript", nargs="?", const=True, default=None, help="Reuse existing transcript. No value = auto-detect output/{video_name}.txt, or pass an explicit path.")
    p.add_argument("--test", type=float, help="Render first N seconds directly, for quick testing", default=None)
    p.add_argument("--clip", type=str, help='Clip range as "start end" in seconds, e.g. --clip "155.16 188.46"', default=None)
    p.add_argument("--batch", nargs="?", const="batch.json", default=None, help='Path to JSON file with an array of {"start_time","end_time","hook"} objects. No value = look up ./batch.json')
    p.add_argument("--font-dir", help="Directory containing custom font file(s)", default=FONT_DIR)
    p.add_argument("--hook", type=str, help="Headline text shown top-center for the whole clip", default=None)
    return p.parse_args()

def load_transcript_file(path: str, test_duration: float = None) -> list:
    transcript = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or not line.startswith("["):
                continue
            try:
                time_part, text = line.split("] ", 1)
                start_str, end_str = time_part[1:].split(" - ")
                if test_duration is not None and float(start_str) > test_duration:
                    break
                transcript.append({
                    "start": float(start_str),
                    "end": float(end_str),
                    "text": text
                })
            except ValueError:
                continue
    return transcript

def render_single_clip(input_video, background_video, base_name, word_data, start_time, end_time, hook_text, font_dir):
    duration = end_time - start_time
    clip_range_suffix = f"{start_time:.2f}-{end_time:.2f}".replace(".", "_")

    sanitized_hook = sanitize_filename(hook_text) if hook_text else ""
    if sanitized_hook:
        output_name = sanitized_hook
    else:
        output_name = f"{base_name}_{clip_range_suffix}"

    output_clip = os.path.join(OUTPUT_DIR, f"{output_name}.mp4")
    temp_ass_file = os.path.join(OUTPUT_DIR, f"{output_name}.ass")

    create_ass_file(word_data, start_time, end_time, temp_ass_file, hook_text=hook_text)

    with open(temp_ass_file, "r", encoding="utf-8") as f:
        ass_content = f.read()
    event_count = ass_content.count("Dialogue:")
    log("INFO", f"ASS file contains {event_count} dialogue events.")
    if event_count == 0:
        log("WARN", "No subtitle events generated - word timestamps may not overlap chosen segment.")

    execute_ffmpeg(input_video, background_video, start_time, duration, temp_ass_file, output_clip, fonts_dir=font_dir)

    if not DEBUG:
        try:
            os.remove(temp_ass_file)
            log("INFO", f"Removed temp subtitle file: {temp_ass_file}")
        except OSError as e:
            log("WARN", f"Could not remove temp subtitle file '{temp_ass_file}': {e}")

    log("INFO", f"Video processing completed successfully: {output_clip}")
    return output_clip

def main():
    args = parse_args()
    input_video = args.input_video
    background_video = args.background_video

    if not os.path.exists(input_video):
        log("ERROR", f"Input file '{input_video}' not found.")
        sys.exit(1)

    render_mode = args.clip is not None or args.test is not None or args.batch is not None

    batch_clips = None
    if args.batch is not None:
        if not os.path.exists(args.batch):
            log("ERROR", f"Batch JSON file '{args.batch}' not found.")
            sys.exit(1)
        with open(args.batch, "r", encoding="utf-8") as f:
            batch_data = json.load(f)
        if not isinstance(batch_data, list) or len(batch_data) == 0:
            log("ERROR", f"Batch JSON must be a non-empty array. Got: {type(batch_data)}")
            sys.exit(1)
        batch_clips = []
        for item in batch_data:
            if "start_time" not in item or "end_time" not in item:
                log("WARN", f"Skipping malformed batch entry (missing keys): {item}")
                continue
            batch_clips.append((
                float(item["start_time"]),
                float(item["end_time"]),
                item.get("hook", "").strip() or None
            ))
        if not batch_clips:
            log("ERROR", "No valid entries found in batch JSON.")
            sys.exit(1)
        log("INFO", f"Loaded {len(batch_clips)} clip(s) from batch file: {args.batch}")

    if render_mode:
        if not background_video:
            log("ERROR", "background_video is required when using --clip, --test, or --batch.")
            sys.exit(1)
        if not os.path.exists(background_video):
            log("ERROR", f"Background file '{background_video}' not found.")
            sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    base_name = os.path.splitext(os.path.basename(input_video))[0]
    default_transcript_path = os.path.join(OUTPUT_DIR, f"{base_name}.txt")
    transcript_file = args.transcript if isinstance(args.transcript, str) else default_transcript_path
    load_existing_transcript = args.transcript is not None
    word_transcript_file = os.path.join(OUTPUT_DIR, f"{base_name}.json")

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

        # manual/batch ranges may fall anywhere in the video, so don't truncate transcript loading/transcribing to test_duration
        load_max_duration = test_duration if (manual_start is None and batch_clips is None) else None

        if load_existing_transcript:
            if not os.path.exists(transcript_file):
                log("ERROR", f"Transcript file '{transcript_file}' not found. Run without --transcript once to generate it.")
                sys.exit(1)
            log("INFO", f"Loading existing transcript from: {transcript_file}")
            transcript = load_transcript_file(transcript_file, load_max_duration)
            if os.path.exists(word_transcript_file):
                with open(word_transcript_file, "r", encoding="utf-8") as f:
                    word_data = json.load(f)
            else:
                log("ERROR", f"Word-level file '{word_transcript_file}' not found. Re-run without --transcript once to generate it.")
                sys.exit(1)
            log("INFO", f"Loaded {len(transcript)} transcript segments, {len(word_data)} words.")
        else:
            transcript, word_data = transcribe_video(input_video, max_duration=load_max_duration)
            with open(transcript_file, "w", encoding="utf-8") as f:
                for item in transcript:
                    f.write(f"[{item['start']:.2f} - {item['end']:.2f}] {item['text']}\n")
            with open(word_transcript_file, "w", encoding="utf-8") as f:
                json.dump(word_data, f)
            log("INFO", f"Full transcript saved to: {transcript_file}")

        if not render_mode:
            log("INFO", "Transcribe-only run complete (no --clip, --test, or --batch given).")
            return

        if batch_clips is not None:
            log("INFO", f"Rendering {len(batch_clips)} clip(s) from batch...")
            outputs = []
            for i, (s, e, h) in enumerate(batch_clips, start=1):
                log("INFO", f"[{i}/{len(batch_clips)}] Rendering {s:.2f}s - {e:.2f}s (hook: {h!r})")
                out = render_single_clip(input_video, background_video, base_name, word_data, s, e, h, args.font_dir)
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
        render_single_clip(input_video, background_video, base_name, word_data, start_time, end_time, hook_text, args.font_dir)
    except Exception as err:
        log("ERROR", f"Pipeline execution failed: {err}")
        sys.exit(1)

if __name__ == "__main__":
    main()
