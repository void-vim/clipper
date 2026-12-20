from clipper.config import (
    KARAOKE_FONT_NAME,
    WORDS_PER_CHUNK,
    KARAOKE_FONT_SIZE,
    HOOK_THUMB_FONT_NAME,
    HOOK_THUMB_FONT_SIZE,
    HOOK_VIDEO_FONT_NAME,
    HOOK_VIDEO_FONT_SIZE,
    HOOK_VIDEO_BOX_PADDING,
)
from clipper.utils import (
    escape_ass_text,
    format_ass_timestamp,
    log,
    short_path,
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
Style: Karaoke,{karaoke_font},{karaoke_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,3,1,8,10,10,1200,1
Style: HookText,{hook_font},{hook_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,{hook_border},0,8,40,40,860,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

# Thumbnail hook header
# with a black outline, lower lines in yellow.
HOOK_THUMB_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: HookThumb,{hook_font},{hook_size},&H00FFFFFF,&H0000FFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,4,8,40,40,860,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def create_ass_file(
    word_data,
    start_time,
    end_time,
    output_path,
    hook_text=None,
    center_karaoke=False,
    karaoke_y: float | None = None,
    hook_y: float | None = None,
    text_scale: float = 1.0,
    hook_scale: float | None = None,
):
    log("INFO", f"Writing karaoke ASS subtitle file")

    if hook_scale is None:
        hook_scale = text_scale

    words_in_range = [
        w for w in word_data
        if w["end"] > start_time and w["start"] < end_time
    ]

    duration = end_time - start_time
    karaoke_size = _scale_size(KARAOKE_FONT_SIZE, text_scale)
    hook_size = _scale_size(HOOK_VIDEO_FONT_SIZE, hook_scale)
    hook_padding = _scale_size(HOOK_VIDEO_BOX_PADDING, hook_scale)
    # Cap stroke width separately from box padding so BorderStyle=1 doesn't over-thicken glyphs.
    hook_border = max(2, min(hook_padding, _scale_size(1, hook_scale)))

    header = ASS_HEADER.format(
        karaoke_font=KARAOKE_FONT_NAME,
        karaoke_size=karaoke_size,
        hook_font=HOOK_VIDEO_FONT_NAME,
        hook_size=hook_size,
        hook_border=hook_border,
    )

    events = (
        _build_hook_events(hook_text, duration, hook_y=hook_y, padding=hook_padding, text_scale=hook_scale)
        if hook_text
        else []
    )

    events.extend(
        _build_karaoke_events(
            word_data,
            start_time,
            end_time,
            words_in_range,
            center=center_karaoke,
            karaoke_y=karaoke_y,
            font_size=karaoke_size,
            active_font_size=_scale_size(KARAOKE_FONT_SIZE + 10, text_scale),
        )
    )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(events))
        f.write("\n")


def create_hook_ass_file(hook_text: str, ass_path: str, duration: float = 1.0):
    log("INFO", f"Writing thumbnail hook ASS file to: {short_path(ass_path)}")

    header = HOOK_THUMB_HEADER.format(
        hook_font=HOOK_THUMB_FONT_NAME,
        hook_size=HOOK_THUMB_FONT_SIZE,
    )

    if hook_text:
        wrapped = wrap_hook_text(hook_text.upper(), max_chars_per_line=20)
        lines = [escape_ass_text(line) for line in wrapped.split("\n")]
        hook_end = format_ass_timestamp(duration)
        line_height = 105
        start_y = 960 - (len(lines) - 1) * line_height // 2

        n = len(lines)
        if n <= 1:
            yellow_count = 0
        else:
            yellow_count = (n + 1) // 2
        white_count = n - yellow_count

        events = []
        for i, line in enumerate(lines):
            color = "\\1c&H0000FFFF&" if i >= white_count else ""
            events.append(
                f"Dialogue: 1,0:00:00.00,{hook_end},HookThumb,,0,0,0,,"
                f"{{\\an5\\pos(540,{start_y + i * line_height})\\frz2\\q2{color}}}{line}"
            )
    else:
        events = []

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(events))
        f.write("\n")


def _scale_size(size: int, text_scale: float) -> int:
    return max(1, round(size * text_scale))


# Lower = tighter lines. 1.0 ≈ font size, ~1.2 is the ASS default.
HOOK_LINE_SPACING = 0.65

def _build_hook_events(
    hook_text: str,
    duration: float,
    hook_y: float | None = None,
    padding: int = HOOK_VIDEO_BOX_PADDING,
    text_scale: float = 1.0,
) -> list:
    if not hook_text:
        return []

    wrapped = wrap_hook_text(hook_text, max_chars_per_line=35)
    hook_lines = [escape_ass_text(line) for line in wrapped.split("\n") if line.strip()]
    if not hook_lines:
        return []

    hook_end = format_ass_timestamp(min(duration, 10.0))
    base_y = hook_y if hook_y is not None else 400.0

    hook_size = _scale_size(HOOK_VIDEO_FONT_SIZE, text_scale)
    line_step = max(1, round(hook_size * HOOK_LINE_SPACING))
    n = len(hook_lines)

    # y of the LAST line's bottom edge (\an2 = bottom-center anchor)
    block_height = (n - 1) * line_step + hook_size
    pos_y = max(base_y - padding, float(block_height + padding))

    events = []
    for i, line in enumerate(hook_lines):
        y = pos_y - (n - 1 - i) * line_step
        events.append(
            f"Dialogue: 1,0:00:00.00,{hook_end},HookText,,0,0,0,,"
            f"{{\\an2\\pos(540,{y:.1f})\\q2}}{line}"
        )
    return events


def _build_karaoke_events(
    word_data: list,
    start_time: float,
    end_time: float,
    words_in_range: list,
    center=False,
    karaoke_y: float | None = None,
    font_size: int = KARAOKE_FONT_SIZE,
    active_font_size: int = KARAOKE_FONT_SIZE + 10,
) -> list:
    events = []

    if center:
        position_tag = r"{\an5\pos(540,960)}"
    elif karaoke_y is not None:
        position_tag = f"{{\\an2\\pos(540,{karaoke_y:.1f})}}"
    else:
        position_tag = ""

    for i in range(0, len(words_in_range), WORDS_PER_CHUNK):
        chunk = words_in_range[i:i + WORDS_PER_CHUNK]

        if not chunk:
            continue

        for j, active_word in enumerate(chunk):
            rel_start = max(0.0, active_word["start"] - start_time)

            next_start = (
                chunk[j + 1]["start"]
                if j + 1 < len(chunk)
                else active_word["end"]
            )

            rel_end = max(
                rel_start,
                min(end_time - start_time, next_start - start_time),
            )

            parts = []

            for k, w in enumerate(chunk):
                word_text = escape_ass_text(w["text"]).upper()

                if k == j:
                    parts.append(
                        f"{{\\c&H0000FFFF&\\fs{active_font_size}}}"
                        f"{word_text}"
                        f"{{\\c&H00FFFFFF&\\fs{font_size}}}"
                    )
                else:
                    parts.append(word_text)

            line_text = position_tag + " ".join(parts)

            events.append(
                f"Dialogue: 0,"
                f"{format_ass_timestamp(rel_start)},"
                f"{format_ass_timestamp(rel_end)},"
                f"Karaoke,,0,0,0,,{line_text}"
            )

    return events
