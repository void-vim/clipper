import glob
import os
import subprocess
import tempfile
import time

from faster_whisper import WhisperModel

from clipper.config import WHISPER_MODEL
from clipper.utils import log

CHUNK_SECONDS = 18 * 60  # keep each chunk under 20 minutes
COOLING_DELAY_SECONDS = 5 * 60


def _ffprobe_duration(path: str) -> float:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(out.stdout.strip())


def _split_video(video_path: str, out_dir: str) -> list:
    pattern = os.path.join(out_dir, "chunk_%03d.mp4")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            video_path,
            "-f",
            "segment",
            "-segment_time",
            str(CHUNK_SECONDS),
            "-reset_timestamps",
            "1",
            "-c",
            "copy",
            pattern,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return sorted(glob.glob(os.path.join(out_dir, "chunk_*.mp4")))


def _transcribe_one(model: WhisperModel, path: str, offset: float) -> tuple:
    segments, _ = model.transcribe(
        path,
        beam_size=1,
        vad_filter=True,
        word_timestamps=True,
    )
    transcript_data = []
    word_data = []
    for segment in segments:
        transcript_data.append({
            "start": segment.start + offset,
            "end": segment.end + offset,
            "text": segment.text.strip(),
        })
        if segment.words:
            for w in segment.words:
                word_data.append({
                    "start": w.start + offset,
                    "end": w.end + offset,
                    "text": w.word.strip(),
                })
    return transcript_data, word_data


def transcribe_video(video_path: str) -> tuple:
    log("INFO", f"Starting transcription using Whisper model '{WHISPER_MODEL}'...")
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")

    total_duration = _ffprobe_duration(video_path)
    if total_duration <= CHUNK_SECONDS:
        transcript_data, word_data = _transcribe_one(model, video_path, 0.0)
        log("INFO", f"Transcribed {len(transcript_data)} segments, {len(word_data)} words.")
        return transcript_data, word_data

    log("INFO", f"Video is {total_duration:.1f}s; splitting into <= {CHUNK_SECONDS}s chunks.")
    with tempfile.TemporaryDirectory() as tmpdir:
        chunks = _split_video(video_path, tmpdir)
        durations = [_ffprobe_duration(c) for c in chunks]
        transcript_data = []
        word_data = []
        offset = 0.0
        for idx, chunk in enumerate(chunks):
            log("INFO", f"Transcribing chunk {idx + 1}/{len(chunks)}...")
            t, w = _transcribe_one(model, chunk, offset)
            transcript_data.extend(t)
            word_data.extend(w)
            offset += durations[idx]
            if idx < len(chunks) - 1:
                log("INFO", f"Cooling down for {COOLING_DELAY_SECONDS}s...")
                time.sleep(COOLING_DELAY_SECONDS)
    log("INFO", f"Transcribed {len(transcript_data)} segments, {len(word_data)} words.")
    return transcript_data, word_data
