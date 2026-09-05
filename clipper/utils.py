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
