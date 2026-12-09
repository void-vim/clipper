import os
import subprocess
import re
import shutil
import tempfile


from clipper.config import FONT_DIR, STICKER_DIR, WATERMARK_GAP
from clipper.utils import escape_drawtext, escape_filter_path, log,short_path


VALID_MODES = ("normal", "streamer", "full-landscape", "full-portrait")


STICKER_MAP = {
    # latin_cross.png
    "jesus christ": "latin_cross.png",
    "go to church": "latin_cross.png",
    "in church": "latin_cross.png",
    "at church": "latin_cross.png",
    "cross": "latin_cross.png",
    "jesus": "latin_cross.png",
    "church": "latin_cross.png",

    # book.png
    "reading a book": "book.png",
    "read a book": "book.png",
    "new chapter": "book.png",
    "next chapter": "book.png",
    "book": "book.png",
    "read": "book.png",
    "reading": "book.png",
    "chapter": "book.png",

    # pray.png
    "praying for you": "pray.png",
    "please god": "pray.png",
    "dear god": "pray.png",
    "god help": "pray.png",
    "pray": "pray.png",
    "praying": "pray.png",
    "amen": "pray.png",

    # awe.png
    "oh my god": "awe.png",
    "oh my gosh": "awe.png",
    "no way": "awe.png",
    "are you serious": "awe.png",
    "for real": "awe.png",

    # bicep_muscle.png
    "too strong": "bicep_muscle.png",
    "gym time": "bicep_muscle.png",
    "at the gym": "bicep_muscle.png",
    "hit the gym": "bicep_muscle.png",
    "workout time": "bicep_muscle.png",
    "strong": "bicep_muscle.png",
    "bicep": "bicep_muscle.png",
    "flex": "bicep_muscle.png",

    # clown.png
    "total clown": "clown.png",
    "what a clown": "clown.png",
    "complete joke": "clown.png",
    "acting silly": "clown.png",
    "clown": "clown.png",
    "silly": "clown.png",
    "joke": "clown.png",

    # cry.png
    "i'm crying": "cry.png",
    "im crying": "cry.png",
    "crying right now": "cry.png",
    "so sad": "cry.png",
    "very sad": "cry.png",
    "cry": "cry.png",
    "crying": "cry.png",

    # dizzy_face.png
    "so confused": "dizzy_face.png",
    "super confused": "dizzy_face.png",
    "what is happening": "dizzy_face.png",
    "what's going on": "dizzy_face.png",
    "whats going on": "dizzy_face.png",
    "completely lost": "dizzy_face.png",
    "dizzy": "dizzy_face.png",
    "confused": "dizzy_face.png",
    "lost": "dizzy_face.png",

    # dog.png
    "good boy": "dog.png",
    "good girl": "dog.png",
    "cute dog": "dog.png",
    "cute puppy": "dog.png",
    "dog": "dog.png",
    "puppy": "dog.png",

    # earth.png
    "around the world": "earth.png",
    "all over the world": "earth.png",
    "save the planet": "earth.png",
    "planet earth": "earth.png",
    "earth": "earth.png",
    "world": "earth.png",
    "global": "earth.png",

    # exploding_head.png
    "mind blown": "exploding_head.png",
    "mindblown": "exploding_head.png",
    "head exploded": "exploding_head.png",
    "my mind is blown": "exploding_head.png",
    "so shocked": "exploding_head.png",
    "shocked": "exploding_head.png",
    "unbelievable": "exploding_head.png",

    # fearful.png
    "i'm scared": "fearful.png",
    "im scared": "fearful.png",
    "so scary": "fearful.png",
    "too scary": "fearful.png",
    "kind of scared": "fearful.png",
    "scared": "fearful.png",
    "afraid": "fearful.png",

    # fire.png
    "so fire": "fire.png",
    "straight fire": "fire.png",
    "pure fire": "fire.png",
    "on fire": "fire.png",
    "fire": "fire.png",
    "lit": "fire.png",

    # flushed.png
    "so awkward": "flushed.png",
    "i'm blushing": "flushed.png",
    "im blushing": "flushed.png",
    "face red": "flushed.png",
    "flushed": "flushed.png",
    "blush": "flushed.png",

    # grinning.png
    "so happy": "grinning.png",
    "very happy": "grinning.png",
    "big smile": "grinning.png",
    "so excited": "grinning.png",
    "smile": "grinning.png",
    "happy": "grinning.png",
    "excited": "grinning.png",

    # hot_face.png
    "so hot": "hot_face.png",
    "way too hot": "hot_face.png",
    "too hot": "hot_face.png",
    "burning up": "hot_face.png",
    "sweating": "hot_face.png",

    # meme_drake_smiling.png
    "i approve": "meme_drake_smiling.png",
    "this is it": "meme_drake_smiling.png",
    "that's it": "meme_drake_smiling.png",
    "thats it": "meme_drake_smiling.png",
    "hell yes": "meme_drake_smiling.png",
    "stonks": "meme_drake_smiling.png",
    "yes": "meme_drake_smiling.png",

    # meme_man_face.png
    "big cringe": "meme_man_face.png",
    "so cringe": "meme_man_face.png",
    "pure cringe": "meme_man_face.png",
    "awkward moment": "meme_man_face.png",
    "cringe": "meme_man_face.png",

    # meme_salt_bae.png
    "extra salt": "meme_salt_bae.png",
    "more salt": "meme_salt_bae.png",
    "add salt": "meme_salt_bae.png",
    "i put": "meme_salt_bae.png",
    "salt": "meme_salt_bae.png",
    "seasoning": "meme_salt_bae.png",

    # mending_heart.png
    "broken heart": "mending_heart.png",
    "heart broken": "mending_heart.png",
    "my heart hurts": "mending_heart.png",
    "heartbreak": "mending_heart.png",
    "healing": "mending_heart.png",

    # monkey_face.png
    "i'm embarrassed": "monkey_face.png",
    "im embarrassed": "monkey_face.png",
    "im embarased": "monkey_face.png",
    "i'm embarased": "monkey_face.png",
    "my bad": "monkey_face.png",
    "embarrassed": "monkey_face.png",
    "oops": "monkey_face.png",

    # ninja.png
    "ninja mode": "ninja.png",
    "stealth mode": "ninja.png",
    "sneaky": "ninja.png",
    "stealth": "ninja.png",
    "ninja": "ninja.png",
    "hidden": "ninja.png",

    # oh_no.png
    "oh no": "oh_no.png",
    "uh oh": "oh_no.png",
    "big mistake": "oh_no.png",
    "bad news": "oh_no.png",

    # pleading_face.png
    "pretty please": "pleading_face.png",
    "puppy eyes": "pleading_face.png",
    "please": "pleading_face.png",
    "precious": "pleading_face.png",

    # sad.png
    "feel down": "sad.png",
    "feeling down": "sad.png",
    "so down": "sad.png",
    "sad": "sad.png",
    "unhappy": "sad.png",

    # scream.png
    "freak out": "scream.png",
    "freaking out": "scream.png",
    "screaming right now": "scream.png",
    "scream": "scream.png",
    "panic": "scream.png",

    # sick.png
    "feel sick": "sick.png",
    "feeling sick": "sick.png",
    "i'm sick": "sick.png",
    "im sick": "sick.png",
    "sick": "sick.png",
    "nauseous": "sick.png",

    # skull.png
    "i'm dead": "skull.png",
    "im dead": "skull.png",
    "bro is dead": "skull.png",
    "dead": "skull.png",

    # sleeping.png
    "going to sleep": "sleeping.png",
    "go to sleep": "sleeping.png",
    "so sleepy": "sleeping.png",
    "fall asleep": "sleeping.png",
    "sleeping": "sleeping.png",
    "sleepy": "sleeping.png",

    # sunglasses_geek.png
    "big brain": "sunglasses_geek.png",
    "smart move": "sunglasses_geek.png",
    "geek": "sunglasses_geek.png",
    "nerd": "sunglasses_geek.png",
    "smart": "sunglasses_geek.png",

    # sunglasses.png
    "too cool": "sunglasses.png",
    "stay chill": "sunglasses.png",
    "that was cool": "sunglasses.png",
    "so cool": "sunglasses.png",
    "sunglasses": "sunglasses.png",
    "cool": "sunglasses.png",

    # tears_of_joy.png
    "so funny": "tears_of_joy.png",
    "too funny": "tears_of_joy.png",
    "lol": "tears_of_joy.png",

    # test_tube.png
    "run a test": "test_tube.png",
    "science time": "test_tube.png",
    "do a test": "test_tube.png",
    "experiment": "test_tube.png",
}

_SORTED_KEYS = sorted(STICKER_MAP.keys(), key=len, reverse=True)
# Alternation in regex picks the first matching branch in left-to-right order of _SORTED_KEYS.
_PATTERN = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(k) for k in _SORTED_KEYS) + r")(?!\w)",
    re.IGNORECASE,
)


def _normalize_text(text: str) -> str:
    # Normalize curly apostrophes so phrases like "i’m crying" match "i'm crying".
    return text.replace("\u2019", "'").replace("\u2018", "'").lower()


def find_stickers(text: str) -> list[str]:
    if not text:
        return []
    normalized = _normalize_text(text)
    seen = set()
    matches = []
    for match in _PATTERN.finditer(normalized):
        sticker = STICKER_MAP[match.group(0)]
        if sticker not in seen:
            seen.add(sticker)
            matches.append(sticker)
    return matches


def pick_sticker(text: str) -> str | None:
    if not text:
        return None
    normalized = _normalize_text(text)
    # Match longest trigger anywhere in the text first rather than scanning left-to-right.
    for key in _SORTED_KEYS:
        if re.search(r"(?<!\w)" + re.escape(key) + r"(?!\w)", normalized):
            path = os.path.join(STICKER_DIR, STICKER_MAP[key])
            if os.path.exists(path):
                return path
    return None

def normalize_mode(mode: str | None) -> str:
    resolved = (mode or "normal").strip().lower()
    if resolved not in VALID_MODES:
        raise ValueError(
            f"Unsupported rendering mode: {mode} (expected one of: {', '.join(VALID_MODES)})"
        )
    return resolved


def _build_ass_filter(ass_file: str) -> str:
    escaped_ass = escape_filter_path(ass_file)
    if os.path.isdir(FONT_DIR):
        escaped_fontsdir = escape_filter_path(FONT_DIR)
        return f"ass={escaped_ass}:fontsdir={escaped_fontsdir}"
    return f"ass={escaped_ass}"

def _get_video_dimensions(video_path: str) -> tuple[int, int]:
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "csv=p=0:s=x",
        video_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    w_str, h_str = res.stdout.strip().split("x")
    return int(w_str), int(h_str)


def _resolve_banner_path(banner_path: str | None) -> str | None:
    if not banner_path:
        return None
    if os.path.exists(banner_path):
        return os.path.abspath(banner_path)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(project_root, banner_path)
    if os.path.exists(candidate):
        return candidate
    log("WARN", f"Banner not found, skipping: {banner_path}")
    return None

def _resolve_watermark_path(watermark_path: str | None) -> str | None:
    if not watermark_path:
        return None
    if os.path.exists(watermark_path):
        return os.path.abspath(watermark_path)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(project_root, watermark_path)
    if os.path.exists(candidate):
        return candidate
    log("WARN", f"Watermark not found, skipping: {watermark_path}")
    return None

def compute_normal_fg_bounds(video_path: str) -> tuple[float, float]:
    src_w, src_h = _get_video_dimensions(video_path)
    fg_h = round((src_h * (1620 / src_w)) / 2) * 2
    fg_top = (1920.0 - fg_h) / 2.0
    fg_bottom = (1920.0 + fg_h) / 2.0
    return fg_top, fg_bottom

def execute_ffmpeg(
    input_vid: str,
    bg_vid: str,
    start: float,
    duration: float,
    ass_file: str,
    out_file: str,
    sticker_path: str = None,
    sticker_events: list = None,
    mode: str = "normal",
    facecam_crop: dict = None,
    banner_path: str = None,
    watermark_path: str = None,
):
    log("INFO", "Executing FFmpeg render pipeline...")
    mode = normalize_mode(mode)

    resolved_banner = _resolve_banner_path(banner_path) if mode in ("normal", "full-landscape") else None
    resolved_watermark = None
    watermark_text = None
    if watermark_path:
        candidate = watermark_path
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if os.path.exists(candidate):
            resolved_watermark = os.path.abspath(candidate)
        elif os.path.exists(os.path.join(project_root, candidate)):
            resolved_watermark = os.path.abspath(os.path.join(project_root, candidate))
        else:
            watermark_text = watermark_path
    next_input_idx = 1
    if resolved_watermark:
        watermark_input_idx = next_input_idx
        next_input_idx += 1
    banner_input_idx = None

    if mode == "streamer":
        x, y, w, h = _validate_facecam_crop(facecam_crop)

        base = (
            "[0:v]split=2[game_src][cam_src];"
            "[game_src]"
            "scale=1080:960:force_original_aspect_ratio=increase,"
            "crop=1080:960,"
            "setsar=1[game];"
            "[cam_src]"
            f"crop=w=iw*{w:.8f}:h=ih*{h:.8f}:"
            f"x=iw*{x:.8f}:y=ih*{y:.8f},"
            "scale=1080:960:force_original_aspect_ratio=increase,"
            "crop=1080:960,"
            "setsar=1[cam];"
            "[game][cam]vstack=inputs=2[vbase]"
        )

    elif mode == "full-landscape":
        _src_w, _src_h = _get_video_dimensions(input_vid)
        _scaled_h = round(_src_h * (1080.0 / _src_w))
        if _scaled_h > 1920:
            _scaled_h = round(_src_h * (1920.0 / _src_h))
        fg_bottom_landscape = (1920.0 + _scaled_h) / 2.0
        base = (
            "[0:v]"
            "scale=1080:1920:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,"
            "setsar=1[vbg]"
        )
        if resolved_banner:
            banner_input_idx = next_input_idx
            next_input_idx += 1
            base += (
                f";[{banner_input_idx}:v]scale=1080:-2,format=rgba[banner];"
                f"[vbg][banner]overlay=(W-w)/2:{fg_bottom_landscape:.1f}[vbase]"
            )
        else:
            base += ";[vbg]null[vbase]"

    elif mode == "full-portrait":
        base = (
            "[0:v]"
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,"
            "setsar=1[vbase]"
        )

    else:
        src_w, src_h = _get_video_dimensions(input_vid)
        # Foreground scales to width 1620 with even height on a 1920px canvas.
        fg_h = round((src_h * (1620 / src_w)) / 2) * 2
        fg_top = (1920.0 - fg_h) / 2.0
        fg_bottom = (1920.0 + fg_h) / 2.0

        base = (
            "[0:v]"
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920[bg];"
            "[bg]"
            "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill[bg_dark];"
            "[0:v]"
            "scale=1620:-2[fg];"
            "[bg_dark][fg]"
            "overlay=(W-w)/2:(H-h)/2[vfg]"
        )

        if resolved_banner:
            banner_input_idx = next_input_idx
            next_input_idx += 1
            y_pos = f"min(H-h\\,{fg_bottom:.1f})"
            base += (
                f";[{banner_input_idx}:v]scale=1080:-2,format=rgba[banner];"
                f"[vfg][banner]overlay=(W-w)/2:{y_pos}[vbase]"
            )
        else:
            base += ";[vfg]null[vbase]"

    filter_parts = [base]
    current = "vbase"

    if ass_file:
        filter_parts.append(f"[{current}]{_build_ass_filter(ass_file)}[vass]")
        current = "vass"

    if resolved_watermark and watermark_input_idx is not None:
        filter_parts.append(f"[{watermark_input_idx}:v]scale=220:-2,format=rgba[wmmedia]")
        if mode == "full-landscape":
            _sw, _sh = _get_video_dimensions(input_vid)
            _sch = round(_sh * (1080.0 / _sw))
            if _sch > 1920:
                _sch = round(_sh * (1920.0 / _sh))
            _top = (1920.0 - _sch) / 2.0
            filter_parts.append(f"[{current}][wmmedia]overlay={WATERMARK_GAP}:{_top + WATERMARK_GAP}[vwm]")
        elif mode == "normal":
            _sw, _sh = _get_video_dimensions(input_vid)
            _fh = round((_sh * (1620.0 / _sw)) / 2) * 2
            _top = (1920.0 - _fh) / 2.0
            filter_parts.append(f"[{current}][wmmedia]overlay={WATERMARK_GAP}:{_top + WATERMARK_GAP}[vwm]")
        else:
            filter_parts.append(f"[{current}][wmmedia]overlay={WATERMARK_GAP}:{WATERMARK_GAP}[vwm]")
        current = "vwm"
    elif watermark_text:
        escaped_wm = escape_drawtext(watermark_text)
        filter_parts.append(
            f"[{current}]"
            f"drawtext=text='{escaped_wm}':"
            "fontcolor=white@0.6:"
            "fontsize=32:"
            "borderw=1:"
            "bordercolor=black@0.5:"
            "x=(w-tw)/2:"
            "y=(h-th)/2+100"
            "[vwm]"
        )
        current = "vwm"

    events = [
        e for e in (sticker_events or [])
        if e.get("path") and os.path.exists(e["path"])
    ]

    if not events and sticker_path and os.path.exists(sticker_path):
        events = [{
            "path": sticker_path,
            "start": 0,
            "end": duration,
        }]

    sticker_inputs = []
    for event in events:
        sticker_inputs.append((next_input_idx, event))
        next_input_idx += 1

    for idx, (input_idx, event) in enumerate(sticker_inputs):
        sticker_label = f"sticker{idx}"
        filter_parts.append(f"[{input_idx}:v]scale=140:140[{sticker_label}]")

        output_label = "vout" if idx == len(sticker_inputs) - 1 else f"v{idx}"
        start_time = max(0.0, float(event.get("start", 0)))
        end_time = min(duration, float(event.get("end", duration)))

        if end_time <= start_time:
            continue

        enable = f"enable='between(t,{start_time:.3f},{end_time:.3f})'"
        filter_parts.append(
            f"[{current}][{sticker_label}]"
            f"overlay=(W-w)/2:1050:{enable}"
            f"[{output_label}]"
        )
        current = output_label

    if current != "vout":
        filter_parts.append(f"[{current}]null[vout]")

    filter_complex = ";".join(filter_parts)

    cmd = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-hide_banner",
        "-loglevel", "info",
        "-ss", str(start),
        "-i", input_vid,
    ]

    if resolved_watermark:
        cmd += ["-stream_loop", "-1", "-i", resolved_watermark]

    if banner_input_idx is not None:
        cmd += ["-stream_loop", "-1", "-i", resolved_banner]

    for _, event in sticker_inputs:
        cmd += ["-i", event["path"]]

    cmd += [
        "-t", str(duration),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "0:a?",
        "-r", "30",
        "-preset", "ultrafast",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-movflags", "+faststart",
        "-shortest",
        out_file,
    ]

    _run_ffmpeg(cmd, "FFmpeg render failed")
    log("INFO", "Rendered successfully")


def prepend_thumbnail_to_video(video_path: str, thumb_path: str, duration: float = 0.2):
    if not os.path.exists(thumb_path):
        log("WARN", f"Thumbnail not found for burn-in: {short_path(thumb_path) }")
        return

    tmp_out = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
    try:
        filter_complex = (
            f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
            f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[v0];"
            f"[1:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p[v1];"
            f"anullsrc=channel_layout=stereo:sample_rate=44100:d={duration}[a0];"
            f"[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo:sample_rates=44100[a1];"
            f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
        )
        cmd = [
            "ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "info",
            "-loop", "1", "-t", str(duration), "-i", thumb_path,
            "-i", video_path,
            "-filter_complex", filter_complex,
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            tmp_out,
        ]
        _run_ffmpeg(cmd, "FFmpeg thumbnail prepend failed")
        shutil.move(tmp_out, video_path)
        os.remove(thumb_path)
        log("INFO", f"Prepended and removed thumbnail")
    finally:
        if os.path.exists(tmp_out):
            os.remove(tmp_out)


def render_thumbnail(
    input_vid: str,
    top_start: float,
    bottom_start: float,
    out_img: str,
    hook_ass_file: str = None,
    ass_file: str = None,
    mode: str = "normal",
    facecam_crop: dict = None,
):
    log("INFO", "Executing FFmpeg thumbnail render...")
    mode = normalize_mode(mode)

    if mode == "streamer":
        x, y, w, h = _validate_facecam_crop(facecam_crop)

        filter_parts = [
            # Gameplay: top half.
            "[0:v]"
            "scale=1080:960:force_original_aspect_ratio=increase,"
            "crop=1080:960,"
            "setsar=1[top]",

            # Facecam: bottom half, using the same crop as the video.
            "[1:v]"
            f"crop=w=iw*{w:.8f}:h=ih*{h:.8f}:"
            f"x=iw*{x:.8f}:y=ih*{y:.8f},"
            "scale=1080:960:force_original_aspect_ratio=increase,"
            "crop=1080:960,"
            "setsar=1[bot]",

            "[top][bot]vstack=inputs=2[stacked]",
        ]

    else:
        # Original normal-mode thumbnail composition.
        filter_parts = [
            "[0:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[top]",
            "[1:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[bot]",
            "[top][bot]vstack=inputs=2[stacked]",
        ]

    last_label = "stacked"

    if ass_file:
        filter_parts.append(
            f"[{last_label}]{_build_ass_filter(ass_file)}[with_ass]"
        )
        last_label = "with_ass"

    # Hook remains on the thumbnail.
    if hook_ass_file:
        filter_parts.append(
            f"[{last_label}]{_build_ass_filter(hook_ass_file)}[with_hook]"
        )
        last_label = "with_hook"

    filter_parts.append(f"[{last_label}]copy[v]")
    filter_complex = ";".join(filter_parts)

    cmd = [
        "ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "info",
        "-ss", str(top_start), "-i", input_vid,
        "-ss", str(bottom_start), "-i", input_vid,
        "-filter_complex", filter_complex,
        "-map", "[v]",
        "-frames:v", "1",
        out_img,
    ]

    _run_ffmpeg(cmd, "FFmpeg thumbnail render failed")

def _run_ffmpeg(cmd: list[str], error_msg: str):
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    ffmpeg_output = []
    for line in proc.stdout:
        line = line.rstrip()
        ffmpeg_output.append(line)
    proc.wait()
    full_output = "\n".join(ffmpeg_output)

    if proc.returncode != 0:
        log("ERROR", f"{error_msg} (exit code {proc.returncode})")
        log("ERROR", full_output[-3000:])
        raise RuntimeError(error_msg)

    output_lower = full_output.lower()
    font_issue_keywords = ["glyph not found", "cannot find font", "font not found", "unknown font"]
    if any(k in output_lower for k in font_issue_keywords):
        log("WARN", "FFmpeg reported possible font issues:")
        for line in ffmpeg_output:
            if any(k in line.lower() for k in font_issue_keywords):
                log("WARN", line)

def _validate_facecam_crop(facecam_crop):
    log("DEBUG", f"Validating facecam_crop: {facecam_crop}")

    if not isinstance(facecam_crop, dict):
        raise ValueError("Streamer mode requires facecam_crop dictionary.")

    required = ("x", "y", "width", "height")
    if not all(key in facecam_crop for key in required):
        raise ValueError("facecam_crop must contain x, y, width, height.")

    try:
        x = float(facecam_crop["x"])
        y = float(facecam_crop["y"])
        w = float(facecam_crop["width"])
        h = float(facecam_crop["height"])
    except (TypeError, ValueError) as exc:
        raise ValueError("facecam_crop values must be numeric.") from exc

    if x < 0.0 or y < 0.0 or x >= 1.0 or y >= 1.0 or w <= 0.0 or h <= 0.0:
        raise ValueError(
            f"Facecam coordinates must fit inside the source video (0.0-1.0), got: {facecam_crop}"
        )

    if x + w > 1.0:
        log("WARN", f"Clamping facecam width from {w} to {1.0 - x} to stay within frame.")
        w = 1.0 - x

    if y + h > 1.0:
        log("WARN", f"Clamping facecam height from {h} to {1.0 - y} to stay within frame.")
        h = 1.0 - y

    if w <= 0.0 or h <= 0.0:
        raise ValueError(
            f"Facecam coordinates must fit inside the source video (0.0-1.0), got: {facecam_crop}"
        )

    return x, y, w, h

