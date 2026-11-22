import os
import subprocess

from clipper.config import WATERMARK_TEXT
from clipper.utils import escape_drawtext, escape_filter_path, log


def execute_ffmpeg(input_vid: str, bg_vid: str, start: float, duration: float,
                   ass_file: str, out_file: str, fonts_dir: str = None):
    log("INFO", "Executing FFmpeg render pipeline...")

    if ass_file:
        escaped_ass = escape_filter_path(ass_file)
        if fonts_dir and os.path.isdir(fonts_dir):
            escaped_fonts_dir = escape_filter_path(fonts_dir)
            chain = f"[1:v]crop=ih*(9/16):ih,scale=1080:1920,ass={escaped_ass}:fontsdir={escaped_fonts_dir}"
        else:
            if fonts_dir:
                log("WARN", f"fonts_dir '{fonts_dir}' not found, falling back to system fonts.")
            chain = f"[1:v]crop=ih*(9/16):ih,scale=1080:1920,ass={escaped_ass}"
    else:
        chain = "[1:v]crop=ih*(9/16):ih,scale=1080:1920"

    if WATERMARK_TEXT:
        escaped_wm = escape_drawtext(WATERMARK_TEXT)
        chain += (
            f",drawtext=text='{escaped_wm}':fontcolor=white@0.6:fontsize=32:"
            "borderw=1:bordercolor=black@0.5:x=(w-tw)/2:y=(h-th)/2+100"
        )

    filter_complex = chain + "[v]"

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(start),
        "-t", str(duration),
        "-i", input_vid,
        "-stream_loop", "-1",
        "-ss", "0",
        "-t", str(duration),
        "-i", bg_vid,
        "-filter_complex",
        filter_complex,
        "-map", "[v]",
        "-map", "0:a",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-shortest",
        out_file
    ]

    log("DEBUG", f"FFmpeg command: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        log("ERROR", f"FFmpeg failed with exit code {result.returncode}")
        log("ERROR", result.stderr[-3000:])
        raise RuntimeError("FFmpeg render failed")
    else:
        stderr_lower = result.stderr.lower()
        if any(k in stderr_lower for k in ["fontselect", "glyph not found", "cannot find font"]):
            log("WARN", "FFmpeg reported possible font issues - check stderr:")
            for line in result.stderr.splitlines():
                if any(k in line.lower() for k in ["fontselect", "glyph", "font"]):
                    log("WARN", line)
