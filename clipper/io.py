import re

from clipper.utils import log

def get_transcript_paths(input_video: str):
    base_name = os.path.splitext(os.path.basename(input_video))[0]
    transcript_path = os.path.join("./input", f"{base_name}.txt")
    word_transcript_path = os.path.join("./input", f"{base_name}.json")
    return transcript_path, word_transcript_path

def load_transcript_file(path: str) -> list:
    transcript = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or not line.startswith("["):
                continue
            try:
                time_part, text = line.split("] ", 1)
                start_str, end_str = time_part[1:].split(" - ")
                transcript.append({
                    "start": float(start_str),
                    "end": float(end_str),
                    "text": text
                })
            except ValueError:
                continue
    return transcript


def _srt_time_to_seconds(value: str) -> float:
    value = value.strip().replace(",", ".")
    hours, minutes, seconds = value.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def parse_srt_file(path: str) -> tuple:
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    transcript = []
    word_data = []
    blocks = re.split(r"\n\s*\n", content.strip())
    cues = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if len(lines) < 2:
            continue
        timing_line = lines[1] if "-->" in lines[1] else None
        if timing_line is None:
            continue
        start_str, end_str = [part.strip() for part in timing_line.split("-->")]
        start = _srt_time_to_seconds(start_str)
        end = _srt_time_to_seconds(end_str)
        text = " ".join(lines[2:]).strip()
        if not text:
            continue
        cues.append((start, end, text))

    cues.sort(key=lambda cue: (cue[0], cue[1]))
    for index, (start, end, text) in enumerate(cues):
        if index + 1 < len(cues):
            next_start = cues[index + 1][0]
            if next_start > start:
                end = min(end, next_start)
        if end <= start:
            end = start + 0.001
        transcript.append({"start": start, "end": end, "text": text})

        words = text.split()
        if words:
            duration = max(end - start, 0.001)
            step = duration / len(words)
            for index, word in enumerate(words):
                word_start = start + index * step
                word_end = word_start + step
                word_data.append({"start": word_start, "end": word_end, "text": word})

    return transcript, word_data
