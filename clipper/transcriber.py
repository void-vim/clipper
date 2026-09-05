from faster_whisper import WhisperModel

from clipper.config import WHISPER_MODEL
from clipper.utils import log


def transcribe_video(video_path: str, max_duration: float = None) -> tuple:
    log("INFO", f"Starting transcription using Whisper model '{WHISPER_MODEL}'...")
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
