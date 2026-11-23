from clipper.config import DEBUG, OUTPUT_DIR
from clipper.subtitle import create_ass_file
from clipper.utils import log, sanitize_filename
import os

def render_single_clip(input_video, background_video, base_name, word_data,
                       start_time, end_time, hook_text, font_dir):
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

    create_ass_file(word_data, start_time, end_time, temp_ass_file, hook_text=hook_text)

    with open(temp_ass_file, "r", encoding="utf-8") as f:
        ass_content = f.read()
    event_count = ass_content.count("Dialogue:")
    log("INFO", f"ASS file contains {event_count} dialogue events.")
    if event_count == 0:
        log("WARN", "No subtitle events generated - word timestamps may not overlap chosen segment.")

    from clipper.renderer import execute_ffmpeg, pick_sticker
    words_in_range = [w for w in word_data if w["end"] > start_time and w["start"] < end_time]
    sticker_events = []
    for w in words_in_range:
        path = pick_sticker(w.get("text", ""))
        if path:
            rel_start = max(0.0, w["start"] - start_time)
            sticker_events.append({"path": path, "start": rel_start, "end": min(duration, rel_start + 1.0)})
    execute_ffmpeg(input_video, background_video, start_time, duration, temp_ass_file, output_clip, fonts_dir=font_dir, sticker_events=sticker_events)

    if not DEBUG:
        try:
            os.remove(temp_ass_file)
            log("INFO", f"Removed temp subtitle file: {temp_ass_file}")
        except OSError as e:
            log("WARN", f"Could not remove temp subtitle file '{temp_ass_file}': {e}")

    log("INFO", f"Video processing completed successfully: {output_clip}")
    return output_clip
