from clipper.config import FONT_NAME, HOOK_FONTSIZE, WORDS_PER_CHUNK
from clipper.utils import (
    escape_ass_text,
    format_ass_timestamp,
    log,
    wrap_hook_text,
)


ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,{font},70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,3,0,5,10,10,10,1
Style: HookBox,{font},70,&HFFFFFF,&HFFFFFF,&HFFFFFF,&HFFFFFF,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: HookText,{font},{hook_fontsize},&H00000000,&H00000000,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,8,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def create_ass_file(word_data: list, start_time: float, end_time: float, ass_path: str, hook_text: str = None):
    log("INFO", f"Writing karaoke ASS subtitle file to: {ass_path}")

    if hook_text:
        hook_text = hook_text.upper()

    words_in_range = [
        w for w in word_data if w["end"] > start_time and w["start"] < end_time
    ]

    duration = end_time - start_time
    header = ASS_HEADER.format(font=FONT_NAME, hook_fontsize=HOOK_FONTSIZE)
    events = _build_hook_events(hook_text, duration) if hook_text else []
    events.extend(_build_karaoke_events(word_data, start_time, end_time, words_in_range))

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(events))
        f.write("\n")


def _build_hook_events(hook_text: str, duration: float) -> list:
    events = []
    hook_end = format_ass_timestamp(duration)
    wrapped = wrap_hook_text(hook_text.upper())
    lines = wrapped.split("\n")
    line_count = len(lines)
    fontsize = HOOK_FONTSIZE
    char_width_ratio = 0.56
    longest_line = max(lines, key=len)
    text_w_est = len(longest_line) * fontsize * char_width_ratio
    padding_x = 50
    padding_y = 45
    box_w = min(1080 - 80, text_w_est + padding_x * 2)
    line_height = fontsize * 1.4
    box_h = line_height * line_count + padding_y * 2
    box_x = (1080 - box_w) / 2
    box_y = 90

    box_path = f"m 0 0 l {box_w:.0f} 0 l {box_w:.0f} {box_h:.0f} l 0 {box_h:.0f}"
    events.append(
        f"Dialogue: 0,0:00:00.00,{hook_end},HookBox,,0,0,0,,"
        f"{{\\an7\\pos({box_x:.0f},{box_y:.0f})\\p1}}{box_path}{{\\p0}}"
    )

    ass_text = escape_ass_text(wrapped).replace("\n", "\\N")
    text_x = 1080 / 2
    text_y = box_y + padding_y
    events.append(
        f"Dialogue: 1,0:00:00.00,{hook_end},HookText,,0,0,0,,"
        f"{{\\an8\\pos({text_x:.0f},{text_y:.0f})}}{ass_text}"
    )
    return events


def _build_karaoke_events(word_data: list, start_time: float, end_time: float, words_in_range: list) -> list:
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
                word_text = escape_ass_text(w["text"]).upper()
                if k == j:
                    parts.append(f"{{\\c&H0000FFFF&\\fs72}}{word_text}{{\\r}}")
                else:
                    parts.append(word_text)
            line_text = " ".join(parts)

            events.append(
                f"Dialogue: 0,{format_ass_timestamp(rel_start)},{format_ass_timestamp(rel_end)},"
                f"Karaoke,,0,0,0,,{line_text}"
            )
    return events
