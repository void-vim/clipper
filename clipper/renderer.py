import os
import subprocess
import re

from clipper.config import WATERMARK_TEXT
from clipper.utils import escape_drawtext, escape_filter_path, log

STICKER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "sticker")

STICKER_MAP = {
    # awe.png
    "wow": "awe.png",
    "whoa": "awe.png",
    "amazed": "awe.png",
    # bicep-muscle.png
    "strong": "bicep-muscle.png",
    "bicep": "bicep-muscle.png",
    "flex": "bicep-muscle.png",
    "muscle": "bicep-muscle.png",
    # clown.png
    "clown": "clown.png",
    "joker": "clown.png",
    "silly": "clown.png",
    # cry.png
    "cry": "cry.png",
    "crying": "cry.png",
    "tears": "cry.png",
    "sob": "cry.png",
    # dizzy_face.png
    "dizzy": "dizzy_face.png",
    "confused": "dizzy_face.png",
    "woozy": "dizzy_face.png",
    # dog.png
    "dog": "dog.png",
    "puppy": "dog.png",
    "bark": "dog.png",
    # earth.png
    "earth": "earth.png",
    "world": "earth.png",
    "globe": "earth.png",
    "planet": "earth.png",
    # exploding_head.png
    "mind blown": "exploding_head.png",
    "mindblown": "exploding_head.png",
    "exploded": "exploding_head.png",
    "shocked": "exploding_head.png",
    # fearful.png
    "fear": "fearful.png",
    "scared": "fearful.png",
    "afraid": "fearful.png",
    "nervous": "fearful.png",
    # fire.png
    "that was cool": "fire.png",
    "fire": "fire.png",
    "lit": "fire.png",
    "awesome": "fire.png",
    # flushed.png
    "flushed": "flushed.png",
    "blush": "flushed.png",
    "blushing": "flushed.png",
    "shy": "flushed.png",
    # grinning.png
    "grin": "grinning.png",
    "smile": "grinning.png",
    "happy": "grinning.png",
    # hot_face.png
    "hot": "hot_face.png",
    "sweating": "hot_face.png",
    "burning": "hot_face.png",
    # meme-drake-smiling.png
    "drake": "meme-drake-smiling.png",
    "approve": "meme-drake-smiling.png",
    "yes": "meme-drake-smiling.png",
    # meme-man-face.png
    "cringe": "meme-man-face.png",
    "awkward": "meme-man-face.png",
    "stonks": "meme-man-face.png",
    # meme-salt-bae.png
    "i put": "meme-salt-bae.png",
    "salt": "meme-salt-bae.png",
    "season": "meme-salt-bae.png",
    "extra": "meme-salt-bae.png",
    # mending_heart.png
    "heartbreak": "mending_heart.png",
    "broken heart": "mending_heart.png",
    "healing": "mending_heart.png",
    # monkey-face.png
    "embarrassed": "monkey-face.png",
    "embarased": "monkey-face.png",
    "monkey": "monkey-face.png",
    "oops": "monkey-face.png",
    # ninja.png
    "n-word": "ninja.png",
    "nword": "ninja.png",
    "nigga": "ninja.png",
    "ninja": "ninja.png",
    "stealth": "ninja.png",
    # oh-no.png
    "oh no": "oh-no.png",
    "uh oh": "oh-no.png",
    "oh-no": "oh-no.png",
    "mistake": "oh-no.png",
    # pleading_face.png
    "please": "pleading_face.png",
    "beg": "pleading_face.png",
    "puppy eyes": "pleading_face.png",
    # sad.png
    "sad": "sad.png",
    "unhappy": "sad.png",
    "down": "sad.png",
    # scream.png
    "scream": "scream.png",
    "aaa": "scream.png",
    "panic": "scream.png",
    "freak out": "scream.png",
    # sick.png
    "sick": "sick.png",
    "ill": "sick.png",
    "nauseous": "sick.png",
    "gross": "sick.png",
    # skull.png
    "skull": "skull.png",
    "dead": "skull.png",
    "i'm dead": "skull.png",
    "im dead": "skull.png",
    # sleeping.png
    "sleep": "sleeping.png",
    "sleeping": "sleeping.png",
    "sleepy": "sleeping.png",
    "zzz": "sleeping.png",
    # sunglasses-geek.png
    "geek": "sunglasses-geek.png",
    "nerd": "sunglasses-geek.png",
    "smart": "sunglasses-geek.png",
    # sunglasses.png
    "cool": "sunglasses.png",
    "sunglasses": "sunglasses.png",
    "chill": "sunglasses.png",
    # tears-of-joy.png
    "funny": "tears-of-joy.png",
    "lol": "tears-of-joy.png",
    "lmao": "tears-of-joy.png",
    "haha": "tears-of-joy.png",
    # test-tube.png
    "test": "test-tube.png",
    "science": "test-tube.png",
    "lab": "test-tube.png",
    "experiment": "test-tube.png",
}

# Sort longest-first so multi-word phrases match before single words.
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


def execute_ffmpeg(input_vid: str, bg_vid: str, start: float, duration: float,
                   ass_file: str, out_file: str, fonts_dir: str = None,
                   sticker_path: str = None, sticker_events: list = None):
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

    events = [e for e in (sticker_events or []) if e.get("path") and os.path.exists(e["path"])]
    if events:
        filter_complex = chain + "[vbase];"
        for idx, e in enumerate(events):
            filter_complex += f"[{2 + idx}:v]scale=220:220[s{idx}];"
        prev = "vbase"
        for idx, e in enumerate(events):
            out = "v" if idx == len(events) - 1 else f"v{idx}"
            enable = f"enable='between(t,{e['start']:.2f},{e['end']:.2f})'"
            filter_complex += f"[{prev}][s{idx}]overlay=(W-w)/2:700:{enable}[{out}];"
            prev = out
        filter_complex = filter_complex.rstrip(";")
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
               "-ss", str(start), "-t", str(duration), "-i", input_vid,
               "-stream_loop", "-1", "-ss", "0", "-t", str(duration), "-i", bg_vid]
        for e in events:
            cmd += ["-i", e["path"]]
        cmd += ["-filter_complex", filter_complex, "-map", "[v]", "-map", "0:a",
                "-c:v", "libx264", "-c:a", "aac", "-shortest", out_file]
    elif sticker_path and os.path.exists(sticker_path):
        filter_complex = (chain + "[vbase];" f"[2:v]scale=220:220[stk];" "[vbase][stk]overlay=(W-w)/2:700[v]")
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
               "-ss", str(start), "-t", str(duration), "-i", input_vid,
               "-stream_loop", "-1", "-ss", "0", "-t", str(duration), "-i", bg_vid,
               "-i", sticker_path, "-filter_complex", filter_complex, "-map", "[v]",
               "-map", "0:a", "-c:v", "libx264", "-c:a", "aac", "-shortest", out_file]
    else:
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
