#!/usr/bin/env python3
import os
import sys
import json
import argparse
import subprocess
import urllib.request
from datetime import timedelta
from faster_whisper import WhisperModel

WHISPER_MODEL = "base"
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1"

def log(level: str, message: str):
    print(f"[{level.upper()}] {message}")

def format_timestamp(seconds: float) -> str:
    td = timedelta(seconds=seconds)
    total_seconds = int(td.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds_rem = divmod(remainder, 60)
    milliseconds = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds_rem:02d},{milliseconds:03d}"

def transcribe_video(video_path: str) -> list:
    log("INFO", f"Starting local transcription using Whisper model '{WHISPER_MODEL}'...")
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(video_path, beam_size=5)

    transcript_data = []
    for segment in segments:
        transcript_data.append({
            "start": segment.start,
            "end": segment.end,
            "text": segment.text.strip()
        })
    log("INFO", f"Transcribed {len(transcript_data)} segments.")
    return transcript_data

def find_best_moment(transcript_data: list) -> tuple:
    log("INFO", f"Sending formatted transcript to local Ollama model '{OLLAMA_MODEL}'...")

    formatted_transcript = ""
    for item in transcript_data:
        formatted_transcript += f"[{item['start']:.2f} - {item['end']:.2f}] {item['text']}\n"

    prompt = f"""Analyze the following transcript from a video/podcast episode and identify ONE single continuous segment 
that is the most hilarious, funny, surprising, or engaging hook (ideal length between 20 to 59 seconds).

Respond STRICTLY in JSON format with two keys: "start_time" and "end_time" (float numbers representing seconds). Do not include any markdown syntax, explanation, or text outside of raw JSON.

Transcript:
{formatted_transcript}"""

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json"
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

    result = json.loads(raw_content)
    log("INFO", f"Highlight segment identified: {result['start_time']}s to {result['end_time']}s")
    return float(result["start_time"]), float(result["end_time"])

def create_srt_file(transcript_data: list, start_time: float, end_time: float, srt_path: str):
    log("INFO", f"Writing temporary SRT file to: {srt_path}")
    sub_index = 1
    with open(srt_path, "w", encoding="utf-8") as f:
        for item in transcript_data:
            if item["end"] > start_time and item["start"] < end_time:
                relative_start = max(0.0, item["start"] - start_time)
                relative_end = min(end_time - start_time, item["end"] - start_time)

                f.write(f"{sub_index}\n")
                f.write(f"{format_timestamp(relative_start)} --> {format_timestamp(relative_end)}\n")
                f.write(f"{item['text']}\n\n")
                sub_index += 1

def execute_ffmpeg(input_vid: str, bg_vid: str, start: float, duration: float, srt_file: str, out_file: str):
    log("INFO", "Executing FFmpeg render pipeline...")

    subtitle_filter = f"subtitles={srt_file}:force_style='Alignment=10,FontSize=20,PrimaryColour=&H00FFFF&,Outline=2'"

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-t", str(duration),
        "-i", input_vid,
        "-ss", "0",
        "-t", str(duration),
        "-i", bg_vid,
        "-filter_complex",
        f"[1:v]crop=ih*(9/16):ih,scale=1080:1920,{subtitle_filter}[v]",
        "-map", "[v]",
        "-map", "0:a",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-shortest",
        out_file
    ]

    log("DEBUG", f"FFmpeg command: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)

def parse_args():
    p = argparse.ArgumentParser(description="Generate vertical short clip from podcast + background video (fully offline).")
    p.add_argument("input_video", help="Path to source podcast/video file")
    p.add_argument("background_video", help="Path to background gameplay video")
    return p.parse_args()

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

    base_name = os.path.splitext(os.path.basename(input_video))[0]
    output_clip = f"{base_name}_short.mp4"
    temp_srt_file = f"{base_name}_subtitle.srt"

    try:
        transcript = transcribe_video(input_video)
        start_time, end_time = find_best_moment(transcript)
        duration = end_time - start_time

        create_srt_file(transcript, start_time, end_time, temp_srt_file)
        execute_ffmpeg(input_video, background_video, start_time, duration, temp_srt_file, output_clip)

        log("INFO", f"Video processing completed successfully: {output_clip}")
    except Exception as err:
        log("ERROR", f"Pipeline execution failed: {err}")
        sys.exit(1)

if __name__ == "__main__":
    main()
