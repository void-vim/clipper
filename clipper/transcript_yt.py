import json
import re
from pathlib import Path
from clipper.utils import log

TIMESTAMP_RE = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{2})$")
DURATION_LABEL_RE = re.compile(
    r"^(?:\d+\s+hours?,?\s*)?(?:\d+\s+minutes?,?\s*)?(?:\d+\s+seconds?)$",
    re.IGNORECASE,
)
PAUSE_PUNCT_RE = re.compile(r"[,;:\-–—]+$")
SENTENCE_PUNCT_RE = re.compile(r"[.!?…]+$")


def _parse_timestamp(line: str) -> float | None:
    match = TIMESTAMP_RE.match(line.strip())
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    total = int(minutes) * 60 + int(seconds)
    if hours:
        total += int(hours) * 3600
    return float(total)


def _word_weight(word: str) -> float:
    cleaned = re.sub(r"[^\w\s'-]", "", word)
    # Floor at 2 chars so short words still get readable screen time.
    weight = float(max(2, len(cleaned)))
    if PAUSE_PUNCT_RE.search(word):
        weight += 1.5
    if SENTENCE_PUNCT_RE.search(word):
        weight += 2.5
    return weight


def _synthesize_words(text: str, start: float, end: float) -> list[dict]:
    words = [w.strip() for w in text.split() if w.strip()]
    if not words:
        return []

    total_duration = max(0.05, end - start)
    weights = [_word_weight(w) for w in words]
    weight_sum = sum(weights) or float(len(words))

    result = []
    cursor = start
    for idx, (word, weight) in enumerate(zip(words, weights)):
        w_start = cursor
        if idx == len(words) - 1:
            w_end = end
        else:
            w_end = cursor + total_duration * (weight / weight_sum)
        result.append({
            "start": round(w_start, 2),
            "end": round(w_end, 2),
            "text": word,
        })
        cursor = w_end
    return result


def parse_youtube_transcript(
    raw_text: str,
    total_duration: float | None = None,
    offset: float = 0.0,
    max_gap: float = 4.0,
) -> tuple[list[dict], list[dict]]:
    log("INFO", "Parsing raw YouTube transcript...")
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

    entries: list[dict] = []
    current_start: float | None = None
    current_lines: list[str] = []

    for line in lines:
        ts = _parse_timestamp(line)
        if ts is not None:
            if current_start is not None and current_lines:
                entries.append({"start": current_start, "text": " ".join(current_lines)})
            current_start = ts
            current_lines = []
            continue

        if DURATION_LABEL_RE.match(line):
            continue

        if line.lower().startswith("chapter ") and ":" in line:
            continue

        if current_start is not None:
            current_lines.append(line)

    if current_start is not None and current_lines:
        entries.append({"start": current_start, "text": " ".join(current_lines)})

    transcript_data: list[dict] = []
    word_data: list[dict] = []

    for idx, entry in enumerate(entries):
        start = max(0.0, entry["start"] + offset)
        word_count = len(entry["text"].split())
        # Cap estimated speech duration so pauses before the next caption do not stretch words.
        estimated_speech_end = start + max(1.2, word_count * 0.45)

        if idx + 1 < len(entries):
            next_start = max(start, entries[idx + 1]["start"] + offset)
            end = min(next_start, start + max_gap, estimated_speech_end)
            if end <= start:
                end = min(next_start, start + max(0.5, word_count * 0.35))
        elif total_duration is not None and total_duration > start:
            end = min(float(total_duration), estimated_speech_end)
        else:
            end = estimated_speech_end

        end = round(max(start + 0.1, end), 2)
        start = round(start, 2)

        transcript_data.append({
            "start": start,
            "end": end,
            "text": entry["text"],
        })
        word_data.extend(_synthesize_words(entry["text"], start, end))

    log("INFO", f"Parsed {len(transcript_data)} segments, {len(word_data)} words.")
    return transcript_data, word_data


def save_whisper_format(
    output_stem: str, transcript_data: list[dict], word_data: list[dict]
) -> None:
    txt_path = Path(f"{output_stem}.txt")
    json_path = Path(f"{output_stem}.json")

    lines = [
        f"[{seg['start']:.2f} - {seg['end']:.2f}] {seg['text']}"
        for seg in transcript_data
    ]
    txt_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    json_path.write_text(json.dumps(word_data, indent=2, ensure_ascii=False), encoding="utf-8")
    log("INFO", f"Saved '{txt_path}' and '{json_path}'.")
