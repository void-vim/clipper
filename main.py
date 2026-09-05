#!/usr/bin/env python3
import os
import sys
import json
import re
import argparse
import subprocess
import urllib.request
from datetime import timedelta
from faster_whisper import WhisperModel

WHISPER_MODEL = "medium"
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1:8b"
WORDS_PER_CHUNK = 4  # 3-4 words visible at once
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

def find_font_file(fonts_dir: str, preferred_name: str = None) -> str:
    if not fonts_dir or not os.path.isdir(fonts_dir):
        return None
    candidates = [f for f in sorted(os.listdir(fonts_dir)) if f.lower().endswith((".ttf", ".otf"))]
    if not candidates:
        return None
    if preferred_name:
        for fname in candidates:
            if preferred_name.lower().replace(" ", "") in fname.lower().replace(" ", "").replace("-", "").replace("_", ""):
                return os.path.join(fonts_dir, fname)
        log("WARN", f"No font file matching '{preferred_name}' found in {fonts_dir}, falling back to '{candidates[0]}'.")
    return os.path.join(fonts_dir, candidates[0])

def escape_drawtext(text: str) -> str:
    # ffmpeg drawtext 'text' param needs these escaped
    text = text.replace("\\", "\\\\")
    text = text.replace(":", "\\:")
    text = text.replace("'", "\u2019")  # curly apostrophe avoids quote-escaping headaches
    text = text.replace("%", "\\%")
    return text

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

def find_best_moment(transcript_data: list) -> list:
    log("INFO", f"Sending formatted transcript to local Ollama model '{OLLAMA_MODEL}'...")

    formatted_transcript = ""
    for item in transcript_data:
        formatted_transcript += f"[{item['start']:.2f} - {item['end']:.2f}] {item['text']}\n"

    prompt = f"""You are a viral clips editor for a comedy/interview podcast channel similar to CONO or Matan Even style content.

Analyze the transcript below and identify all high-potential continuous segments (each 20-59 seconds long) that are likely to go viral as short-form clips (TikTok/Reels/Shorts). If multiple interesting moments exist, return all of them.

Prioritize segments with:
- A shocking, absurd, or unhinged claim/statement
- Rapid back-and-forth arguing or roasting
- A punchline or "gotcha" moment
- Someone getting visibly upset, defensive, or flustered
- A quotable one-liner that stands alone without context
- Escalating tension that peaks

AVOID segments that:
- Require prior context to understand
- Are mostly explanation/rambling without a clear peak
- Are sponsor reads or ads

Respond STRICTLY in JSON format returning a JSON array of objects, where each object contains three keys: "start_time", "end_time" (float numbers in seconds), and "hook" (a short punchy headline, max 8 words, that teases the clip and would work as an on-screen title card). No markdown, no explanation, no extra text.

Example format:
[
  {{"start_time": 155.16, "end_time": 188.46, "hook": "He said WHAT about height boosters?"}},
  {{"start_time": 680.00, "end_time": 718.50, "hook": "\\"I'm the f**king villain\\""}}
]

Transcript:
{formatted_transcript}
"""

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False
    }

    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(req) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        log("ERROR", f"Cannot reach Ollama at {OLLAMA_URL}. Is 'ollama serve' running? ({e})")
        raise

    raw_content = body["response"].strip()
    if raw_content.startswith("```"):
        raw_content = raw_content.replace("```json", "").replace("```", "").strip()

    log("DEBUG", f"Raw Ollama response: {raw_content!r}")

    match = re.search(r"\[.*\]", raw_content, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON array found in Ollama response: {raw_content!r}")

    result = json.loads(match.group(0))
    if not isinstance(result, list) or len(result) == 0:
        raise ValueError(f"Expected non-empty JSON array from Ollama: {result}")

    segments = []
    for item in result:
        if "start_time" not in item or "end_time" not in item:
            log("WARN", f"Skipping malformed segment (missing keys): {item}")
            continue
        hook = item.get("hook", "").strip()
        segments.append((float(item["start_time"]), float(item["end_time"]), hook))

    if not segments:
        raise ValueError(f"No valid segments parsed from Ollama response: {result}")

    log("INFO", f"Identified {len(segments)} candidate segment(s):")
    for s, e, h in segments:
        log("INFO", f"  {s:.2f}s - {e:.2f}s  hook: {h!r}")

    return segments

def create_ass_file(word_data: list, start_time: float, end_time: float, ass_path: str):
    log("INFO", f"Writing karaoke ASS subtitle file to: {ass_path}")

    words_in_range = [
        w for w in word_data if w["end"] > start_time and w["start"] < end_time
    ]

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,{FONT_NAME},70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,3,0,5,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []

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

def execute_ffmpeg(input_vid: str, bg_vid: str, start: float, duration: float, ass_file: str, out_file: str, fonts_dir: str = None, hook_text: str = None):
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

    if hook_text:
        font_file = find_font_file(fonts_dir, preferred_name=FONT_NAME)
        log("INFO", f"Hook text using font file: {font_file}")
        wrapped_text = wrap_hook_text(hook_text)
        box_y = 60
        box_padding = 24

        escaped_text = escape_drawtext(wrapped_text)
        drawtext_parts = [
            f"text='{escaped_text}'",
            "fontcolor=black",
            "fontsize=70",
            "line_spacing=10",
            "box=1",
            "boxcolor=white@1.0",
            f"boxborderw={box_padding}",
            "x=(w-text_w)/2",
            f"y={box_y}",
        ]
        if font_file:
            drawtext_parts.insert(0, f"fontfile={escape_filter_path(font_file)}")
        else:
            log("WARN", "No .ttf/.otf font found in fonts_dir for hook text, using ffmpeg default font.")
        chain += ",drawtext=" + ":".join(drawtext_parts)

    filter_complex = chain + "[v]"

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-t", str(duration),
        "-i", input_vid,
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
    p.add_argument("background_video", help="Path to background gameplay video")
    p.add_argument("--transcript", help="Path to existing transcript text file to skip transcription", default=None)
    p.add_argument("--test", type=float, help="Skip Ollama and render first N seconds directly", default=None)
    p.add_argument("--clip", type=str, help='Manually specify clip range as "start end" in seconds, e.g. --clip "155.16 188.46" (skips Ollama)', default=None)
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

def main():
    args = parse_args()
    input_video = args.input_video
    background_video = args.background_video

    if not os.path.exists(input_video):
        log("ERROR", f"Input file '{input_video}' not found.")
        sys.exit(1)

    if not os.path.exists(background_video):
        log("ERROR", f"Background file '{background_video}' not found.")
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    base_name = os.path.splitext(os.path.basename(input_video))[0]
    transcript_file = args.transcript or os.path.join(OUTPUT_DIR, f"{base_name}.txt")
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

        # manual range may fall anywhere in the video, so don't truncate transcript loading/transcribing to test_duration
        load_max_duration = test_duration if manual_start is None else None

        if args.transcript:
            log("INFO", f"Loading existing transcript from: {args.transcript}")
            transcript = load_transcript_file(args.transcript, load_max_duration)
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

        generated_hook = None

        if manual_start is not None:
            log("INFO", f"Manual mode: rendering {manual_start}s to {manual_end}s without Ollama")
            start_time = manual_start
            end_time = manual_end
            duration = end_time - start_time
        elif test_duration is not None:
            log("INFO", f"Test mode: rendering first {test_duration}s without Ollama")
            start_time = 0.0
            end_time = test_duration
            duration = test_duration
        else:
            candidates = find_best_moment(transcript)
            if len(candidates) == 1:
                start_time, end_time, generated_hook = candidates[0]
            else:
                print("\nMultiple candidate segments found:")
                for idx, (s, e, h) in enumerate(candidates, start=1):
                    print(f"  [{idx}] {s:.2f}s - {e:.2f}s ({e - s:.1f}s)  hook: {h!r}")
                choice = input(f"Pick segment number [1-{len(candidates)}] (default 1): ").strip()
                if not choice:
                    choice = "1"
                try:
                    idx = int(choice)
                    if not (1 <= idx <= len(candidates)):
                        raise ValueError
                except ValueError:
                    log("WARN", f"Invalid choice '{choice}', defaulting to [1].")
                    idx = 1
                start_time, end_time, generated_hook = candidates[idx - 1]
            duration = end_time - start_time

        # --hook flag always wins if given; otherwise use Ollama-generated hook (if any)
        hook_text = args.hook if args.hook else (generated_hook or None)

        clip_suffix = f"{start_time:.2f}-{end_time:.2f}".replace(".", "_")
        output_clip = os.path.join(OUTPUT_DIR, f"{base_name}_{clip_suffix}.mp4")
        temp_ass_file = os.path.join(OUTPUT_DIR, f"{base_name}_{clip_suffix}.ass")

        create_ass_file(word_data, start_time, end_time, temp_ass_file)

        # sanity check: confirm ass file actually has dialogue events
        with open(temp_ass_file, "r", encoding="utf-8") as f:
            ass_content = f.read()
        event_count = ass_content.count("Dialogue:")
        log("INFO", f"ASS file contains {event_count} dialogue events.")
        if event_count == 0:
            log("WARN", "No subtitle events generated - word timestamps may not overlap chosen segment.")

        execute_ffmpeg(input_video, background_video, start_time, duration, temp_ass_file, output_clip, fonts_dir=args.font_dir, hook_text=hook_text)

        log("INFO", f"Video processing completed successfully: {output_clip}")
    except Exception as err:
        log("ERROR", f"Pipeline execution failed: {err}")
        sys.exit(1)

if __name__ == "__main__":
    main()
