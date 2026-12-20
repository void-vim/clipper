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


def parse_time_to_seconds(value) -> float:
    """Parse a time value into seconds.

    Accepts numeric seconds ("920", "920.5"), "MM:SS", and "HH:MM:SS".
    """
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    parts = text.split(":")
    if len(parts) == 1:
        return float(text)
    if len(parts) == 2:
        minutes, seconds = parts
        return float(minutes) * 60 + float(seconds)
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return float(hours) * 3600 + float(minutes) * 60 + float(seconds)
    raise ValueError(f"Invalid time value: {value!r}")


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


def detect_facecam_crop(video_path: str, timestamp: float = 1.0, padding: float = 1.0) -> dict | None:
    try:
        import ctypes, glob
        for pattern in ('libstdc++.so.6', 'libz.so.1'):
            for lib in glob.glob(f'/nix/store/*/{pattern}') if False else glob.glob('/nix/store/*/*/' + pattern):
                try:
                    ctypes.CDLL(lib)
                    break
                except OSError:
                    continue
        import cv2
    except Exception:
        log("WARN", "OpenCV not available; cannot auto-detect facecam.")
        return None

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        log("ERROR", f"Cannot open video for face detection: {video_path}")
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(timestamp * fps)))
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        log("ERROR", "Failed to read frame for face detection.")
        return None

    h, w = frame.shape[:2]
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_path = os.path.join(base_dir, "clipper", "data", "face_detection_yunet_2023mar.onnx")
    if not os.path.exists(model_path):
        log("ERROR", "Face detection model not found.")
        return None
    detector = cv2.FaceDetectorYN_create(model_path, "", (w, h), 0.9, 0.3, 5000)
    _, faces = detector.detect(frame)
    if faces is None or len(faces) == 0:
        log("WARN", "No face detected; facecam_crop not generated.")
        return None

    # Choose largest face.
    face = max(faces, key=lambda f: f[2] * f[3])
    x, y, fw, fh = int(face[0]), int(face[1]), int(face[2]), int(face[3])
    pad_w = int(fw * 1)
    pad_h = int(fh * 1)
    x1 = max(0, x - pad_w)
    y1 = max(0, y - pad_h)
    x2 = min(w, x + fw + pad_w)
    y2 = min(h, y + fh + pad_h)
    crop = {
        "x": x1 / w,
        "y": y1 / h,
        "width": (x2 - x1) / w,
        "height": (y2 - y1) / h,
    }
    log("INFO", f"Auto-detected facecam_crop: {crop}")
    return crop
