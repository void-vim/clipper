import os
from pathlib import Path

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


def wrap_hook_text(text: str, max_chars_per_line: int = 20) -> str:
    words = text.split()
    lines = []
    current = []
    length = 0
    for w in words:
        if current and length + len(w) + 1 > max_chars_per_line:
            lines.append(" ".join(current))
            current = []
            length = 0
        current.append(w)
        length += len(w) + 1
    if current:
        lines.append(" ".join(current))
    return "\n".join(lines)


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def short_path(path: str) -> str:
    if not path:
        return path
    try:
        rel = os.path.relpath(os.path.abspath(path), PROJECT_ROOT)
        return rel if not rel.startswith("..") else path
    except ValueError:
        return path

def default_title(clip_path):
    return os.path.splitext(os.path.basename(clip_path))[0].replace("-", " ").strip()
