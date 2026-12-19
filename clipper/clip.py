import os

from clipper.config import (
    DEBUG,
    FULL_LANDSCAPE_HOOK_SCALE,
    FULL_LANDSCAPE_TEXT_SCALE,
    OUTPUT_DIR,
)
from clipper.subtitle import create_ass_file
from clipper.utils import log, sanitize_filename
from clipper.broll import pick_sticker
from clipper.renderer import (
    execute_ffmpeg,
    normalize_mode,
    _get_video_dimensions,
    compute_normal_fg_bounds,
)

def _compute_normal_karaoke_y(input_video: str, lift_from_bottom: float = 90.0) -> float:
    src_w, src_h = _get_video_dimensions(input_video)
    fg_h = round((src_h * (1620 / src_w)) / 2) * 2
    # Main video is centered vertically on a 1920px canvas.
    fg_bottom = (1920 + fg_h) / 2.0
    return max(200.0, min(1820.0, fg_bottom - lift_from_bottom))

def _compute_full_landscape_karaoke_y(input_video: str, lift_from_bottom: float = 90.0) -> float:
    src_w, src_h = _get_video_dimensions(input_video)
    scaled_h = round(src_h * (1080.0 / src_w))
    if scaled_h > 1920:
        scaled_h = round(src_h * (1920.0 / src_h))
    fg_bottom = (1920.0 + scaled_h) / 2.0
    return max(200.0, min(1820.0, fg_bottom - lift_from_bottom))

def _compute_full_landscape_hook_y(input_video: str) -> float:
    src_w, src_h = _get_video_dimensions(input_video)
    scaled_h = round(src_h * (1080.0 / src_w))
    if scaled_h > 1920:
        scaled_h = round(src_h * (1920.0 / src_h))
    fg_top = (1920.0 - scaled_h) / 2.0
    return fg_top

def _compute_full_portrait_karaoke_y(lift_from_bottom: float = 600.0) -> float:
    return 1920.0 - lift_from_bottom


def render_single_clip(
    input_video,
    base_name,
    word_data,
    start_time,
    end_time,
    hook_text,
    mode="normal",
    facecam_crop=None,
    banner_path=None,
    watermark_path=None,
):
    mode = normalize_mode(mode)

    log("INFO", f"Clip rendering mode: {mode}")

    duration = end_time - start_time
    clip_range_suffix = f"{start_time:.2f}-{end_time:.2f}".replace(".", "_")

    sanitized_hook = sanitize_filename(hook_text) if hook_text else ""
    if sanitized_hook:
        output_name = sanitized_hook
    else:
        output_name = f"{base_name}_{clip_range_suffix}"

    video_output_dir = os.path.join(OUTPUT_DIR, base_name)
    os.makedirs(video_output_dir, exist_ok=True)
    output_clip = os.path.join(video_output_dir, f"{output_name}.mp4")
    temp_ass_file = os.path.join(video_output_dir, f"{output_name}.ass")

    text_scale = 1.0
    hook_scale = 1.0
    if mode == "normal":
        karaoke_y = _compute_normal_karaoke_y(input_video)
        hook_y = compute_normal_fg_bounds(input_video)[0]
    elif mode == "full-landscape":
        karaoke_y = _compute_full_landscape_karaoke_y(input_video)
        hook_y = _compute_full_landscape_hook_y(input_video)
        text_scale = FULL_LANDSCAPE_TEXT_SCALE
        hook_scale = FULL_LANDSCAPE_HOOK_SCALE
    elif mode == "full-portrait":
        karaoke_y = _compute_full_portrait_karaoke_y()
        hook_y = None
    else:
        karaoke_y = None
        hook_y = None
    create_ass_file(
        word_data,
        start_time,
        end_time,
        temp_ass_file,
        hook_text=None if mode in ("streamer", "full-portrait") else hook_text,
        center_karaoke=(mode == "streamer"),
        karaoke_y=karaoke_y,
        hook_y=hook_y,
        text_scale=text_scale,
        hook_scale=hook_scale,
    )

    with open(temp_ass_file, "r", encoding="utf-8") as f:
        ass_content = f.read()
    event_count = ass_content.count("Dialogue:")
    log("INFO", f"ASS file contains {event_count} dialogue events.")
    if event_count == 0:
        log("WARN", "No subtitle events generated - word timestamps may not overlap chosen segment.")

    words_in_range = [w for w in word_data if w["end"] > start_time and w["start"] < end_time]
    sticker_events = []
    for w in words_in_range:
        path = pick_sticker(w.get("text", ""))
        if path:
            rel_start = max(0.0, w["start"] - start_time)
            sticker_events.append({"path": path, "start": rel_start, "end": min(duration, rel_start + 1.0)})

    execute_ffmpeg(
        input_video,
        None,
        start_time,
        duration,
        temp_ass_file,
        output_clip,
        sticker_events=sticker_events,
        mode=mode,
        facecam_crop=facecam_crop,
        banner_path=banner_path,
        watermark_path=watermark_path,
    )

    if not DEBUG:
        try:
            os.remove(temp_ass_file)
            log("INFO", "Removed temp subtitle file")
        except OSError:
            log("WARN", "Could not remove temp subtitle file")

    log("INFO", "Video processing completed successfully")
    return output_clip
