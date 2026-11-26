import os
import subprocess
import re

from clipper.config import WATERMARK_TEXT
from clipper.utils import escape_drawtext, escape_filter_path, log

STICKER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "sticker")

STICKER_MAP = {
    "jesus": "latin_cross.png",
    "book": "book.png",
    "pray": "pray.png",
    # awe.png
    "oh my god": "awe.png",
    "no way": "awe.png",
    "wow": "awe.png",
    "whoa": "awe.png",
    # bicep-muscle.png
    "too strong": "muscle.png",
    "gym time": "muscle.png",
    "strong": "muscle.png",
    "bicep": "muscle.png",
    "flex": "muscle.png",
    # clown.png
    "total clown": "clown.png",
    "what a clown": "clown.png",
    "clown": "clown.png",
    "silly": "clown.png",
    # cry.png
    "i'm crying": "cry.png",
    "im crying": "cry.png",
    "so sad": "cry.png",
    "cry": "cry.png",
    "crying": "cry.png",
    # dizzy_face.png
    "so confused": "dizzy_face.png",
    "what is happening": "dizzy_face.png",
    "dizzy": "dizzy_face.png",
    "confused": "dizzy_face.png",
    # dog.png
    "good boy": "dog.png",
    "good girl": "dog.png",
    "dog": "dog.png",
    "puppy": "dog.png",
    # earth.png
    "around the world": "earth.png",
    "save the planet": "earth.png",
    "earth": "earth.png",
    "world": "earth.png",
    # exploding_head.png
    "mind blown": "exploding_head.png",
    "mindblown": "exploding_head.png",
    "head exploded": "exploding_head.png",
    "shocked": "exploding_head.png",
    # fearful.png
    "i'm scared": "fearful.png",
    "im scared": "fearful.png",
    "so scary": "fearful.png",
    "scared": "fearful.png",
    "afraid": "fearful.png",
    # fire.png
    "that was cool": "fire.png",
    "so fire": "fire.png",
    "straight fire": "fire.png",
    "fire": "fire.png",
    "lit": "fire.png",
    # flushed.png
    "so awkward": "flushed.png",
    "i'm blushing": "flushed.png",
    "im blushing": "flushed.png",
    "flushed": "flushed.png",
    "blush": "flushed.png",
    # grinning.png
    "so happy": "grinning.png",
    "big smile": "grinning.png",
    "smile": "grinning.png",
    "happy": "grinning.png",
    # hot_face.png
    "so hot": "hot_face.png",
    "way too hot": "hot_face.png",
    "burning up": "hot_face.png",
    "sweating": "hot_face.png",
    # meme-drake-smiling.png
    "i approve": "meme-drake-smiling.png",
    "this is it": "meme-drake-smiling.png",
    # meme-man-face.png
    "big cringe": "meme-man-face.png",
    "so cringe": "meme-man-face.png",
    "cringe": "meme-man-face.png",
    "stonks": "meme-man-face.png",
    # meme-salt-bae.png
    "i put": "meme-salt-bae.png",
    "extra salt": "meme-salt-bae.png",
    "salt": "meme-salt-bae.png",
    # mending_heart.png
    "broken heart": "mending_heart.png",
    "heart broken": "mending_heart.png",
    "heartbreak": "mending_heart.png",
    # monkey-face.png
    "i'm embarrassed": "see_no_evil.png",
    "im embarrassed": "see_no_evil.png",
    "im embarased": "see_no_evil.png",
    "my bad": "see_no_evil.png",
    "embarrassed": "see_no_evil.png",
    "oops": "see_no_evil.png",
    # ninja.png
    "n-word": "ninja.png",
    "nword": "ninja.png",
    "nigga": "ninja.png",
    "ninja": "ninja.png",
    # oh-no.png
    "oh no": "oh_no.png",
    "uh oh": "oh_no.png",
    "oh-no": "oh_no.png",
    "big mistake": "oh_no.png",
    # pleading_face.png
    "pretty please": "pleading_face.png",
    "puppy eyes": "pleading_face.png",
    "please": "pleading_face.png",
    # sad.png
    "feel down": "sad.png",
    "so down": "sad.png",
    "sad": "sad.png",
    "unhappy": "sad.png",
    # scream.png
    "freak out": "scream.png",
    "screaming right now": "scream.png",
    "scream": "scream.png",
    "panic": "scream.png",
    # sick.png
    "feel sick": "sick.png",
    "i'm sick": "sick.png",
    "im sick": "sick.png",
    "sick": "sick.png",
    "nauseous": "sick.png",
    # skull.png
    "i'm dead": "skull.png",
    "im dead": "skull.png",
    "bro is dead": "skull.png",
    # sleeping.png
    "going to sleep": "sleeping.png",
    "so sleepy": "sleeping.png",
    "fall asleep": "sleeping.png",
    "sleeping": "sleeping.png",
    "sleepy": "sleeping.png",
    # sunglasses-geek.png
    "big brain": "geek.png",
    "geek": "geek.png",
    "nerd": "geek.png",
    # sunglasses.png
    "too cool": "sunglasses.png",
    "stay chill": "sunglasses.png",
    "sunglasses": "sunglasses.png",
    "cool": "sunglasses.png",
    # tears-of-joy.png
    "so funny": "tears-of-joy.png",
    "i can't": "tears-of-joy.png",
    "i cant": "tears-of-joy.png",
    "lol": "tears-of-joy.png",
    "lmao": "tears-of-joy.png",
    # test-tube.png
    "run a test": "test_tube.png",
    "science time": "test_tube.png",
    "test": "test_tube.png",
    "experiment": "test_tube.png",
}

# Longer phrases are matched first so multi-word triggers take priority over single words.
_SORTED_KEYS = sorted(STICKER_MAP.keys(), key=len, reverse=True)
_PATTERN = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(k) for k in _SORTED_KEYS) + r")(?!\w)",
    re.IGNORECASE,
)


def find_stickers(text: str) -> list[str]:
    seen = set()
    matches = []
    for match in _PATTERN.finditer(text):
        sticker = STICKER_MAP[match.group(0).lower()]
        if sticker not in seen:
            seen.add(sticker)
            matches.append(sticker)
    return matches

def pick_sticker(text: str):
    if not text:
        return None
    low = text.lower()
    for key, name in STICKER_MAP.items():
        if key in low:
            path = os.path.join(STICKER_DIR, name)
            if os.path.exists(path):
                return path
    return None

def render_thumbnail(input_vid: str, top_start: float, bottom_start: float,
                     out_img: str, hook_ass_file: str = None, ass_file: str = None):
    log("INFO", "Executing FFmpeg thumbnail render...")

    filter_parts = [
        "[0:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[top]",
        "[1:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[bot]",
        "[top][bot]vstack=inputs=2[stacked]",
    ]

    last_label = "stacked"
    if ass_file:
        escaped_ass = escape_filter_path(ass_file)
        filter_parts.append(f"[{last_label}]ass={escaped_ass}[with_ass]")
        last_label = "with_ass"

    if hook_ass_file:
        escaped_hook_ass = escape_filter_path(hook_ass_file)
        filter_parts.append(f"[{last_label}]ass={escaped_hook_ass}[with_hook]")
        last_label = "with_hook"

    if WATERMARK_TEXT:
        escaped_wm = escape_drawtext(WATERMARK_TEXT)
        filter_parts.append(
            f"[{last_label}]drawtext=text='{escaped_wm}':fontcolor=white@0.6:fontsize=32:"
            "borderw=1:bordercolor=black@0.5:x=(w-tw)/2:y=(h-th)/2+100[with_wm]"
        )
        last_label = "with_wm"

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
    if any(k in output_lower for k in ["fontselect", "glyph not found", "cannot find font"]):
        log("WARN", "FFmpeg reported possible font issues:")
        for line in ffmpeg_output:
            if any(k in line.lower() for k in ["fontselect", "glyph", "font"]):
                log("WARN", line)

def execute_ffmpeg(input_vid: str, bg_vid: str, start: float, duration: float,
                   ass_file: str, out_file: str,
                   sticker_path: str = None, sticker_events: list = None):
    log("INFO", "Executing FFmpeg render pipeline...")

    # Always use the input video as the background: zoom to cover 1080x1920 then blur.
    base = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[bg];[bg]drawbox=0:0:iw:ih:black@0.4:t=fill[bg_dark];[0:v]scale=1620:-2[fg];[bg_dark][fg]overlay=(W-w)/2:(H-h)/2"
    filters = []
    if ass_file:
        escaped_ass = escape_filter_path(ass_file)
        filters.append(f"ass={escaped_ass}")
    if WATERMARK_TEXT:
        escaped_wm = escape_drawtext(WATERMARK_TEXT)
        filters.append(
            f"drawtext=text='{escaped_wm}':fontcolor=white@0.6:fontsize=32:"
            "borderw=1:bordercolor=black@0.5:x=(w-tw)/2:y=(h-th)/2+100"
        )
    chain = base + ("," + ",".join(filters) if filters else "")

    events = [e for e in (sticker_events or []) if e.get("path") and os.path.exists(e["path"])]
    if events:
        filter_complex = chain + "[vbase];"
        for idx, e in enumerate(events):
            filter_complex += f"[{1 + idx}:v]scale=140:140[s{idx}];"
        prev = "vbase"
        for idx, e in enumerate(events):
            out = "v" if idx == len(events) - 1 else f"v{idx}"
            enable = f"enable='between(t,{e['start']:.2f},{e['end']:.2f})'"
            filter_complex += f"[{prev}][s{idx}]overlay=(W-w)/2:1050:{enable}[{out}];"
            prev = out
        filter_complex = filter_complex.rstrip(";")
        cmd = ["ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "info",
               "-ss", str(start), "-i", input_vid]
        for e in events:
            cmd += ["-i", e["path"]]
        cmd += ["-t", str(duration), "-filter_complex", filter_complex, "-map", "[v]", "-map", "0:a",
                "-r", "30", "-preset", "ultrafast", "-c:v", "libx264", "-c:a", "aac", out_file]
    elif sticker_path and os.path.exists(sticker_path):
        filter_complex = (chain + "[vbase];" f"[1:v]scale=140:140[stk];" "[vbase][stk]overlay=(W-w)/2:1050[v]")
        cmd = ["ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "info",
               "-ss", str(start), "-i", input_vid,
               "-i", sticker_path,
               "-t", str(duration), "-filter_complex", filter_complex, "-map", "[v]",
               "-map", "0:a", "-r", "30", "-preset", "ultrafast", "-c:v", "libx264", "-c:a", "aac", out_file]
    else:
        filter_complex = chain + "[v]"
        cmd = [
            "ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "info",
            "-ss", str(start),
            "-i", input_vid,
            "-t", str(duration),
            "-filter_complex",
            filter_complex,
            "-map", "[v]",
            "-map", "0:a",
            "-r", "30",
            "-preset", "ultrafast",
            "-c:v", "libx264",
            "-c:a", "aac",
            out_file
        ]

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    ffmpeg_output = []
    for line in proc.stdout:
        line = line.rstrip()
        ffmpeg_output.append(line)
    proc.wait()
    full_output = "\n".join(ffmpeg_output)

    if proc.returncode != 0:
        log("ERROR", f"FFmpeg failed with exit code {proc.returncode}")
        log("ERROR", full_output[-3000:])
        raise RuntimeError("FFmpeg render failed")
    else:
        output_lower = full_output.lower()
        if any(k in output_lower for k in ["fontselect", "glyph not found", "cannot find font"]):
            log("WARN", "FFmpeg reported possible font issues:")
            for line in ffmpeg_output:
                if any(k in line.lower() for k in ["fontselect", "glyph", "font"]):
                    log("WARN", line)
