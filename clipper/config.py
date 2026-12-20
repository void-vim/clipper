import os
from zoneinfo import ZoneInfo

WHISPER_MODEL = "small"
DEBUG = False  # when False, temp .ass file is deleted after render
WORDS_PER_CHUNK = 1  # 3-4 words visible at once

KARAOKE_FONT_NAME = "Luckiest Guy"  # must match font's internal name, not filename use `fc-scan --format "%{family}\n" input/font/LuckiestGuy.ttf`
KARAOKE_FONT_SIZE = 90

HOOK_THUMB_FONT_NAME = "Anton"
HOOK_THUMB_FONT_SIZE = 150

HOOK_VIDEO_FONT_NAME = "Poppins"
HOOK_VIDEO_FONT_SIZE = 100
HOOK_VIDEO_BOX_PADDING = 0
HOOK_VIDEO_LINE_SPACING = 0.65 # Lower = tighter lines.

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "font")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
STICKER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "sticker")

FULL_LANDSCAPE_TEXT_SCALE = 0.7
FULL_LANDSCAPE_HOOK_SCALE = 0.85

CHUNK_SECONDS = 10 * 60  # keep each chunk under 20 minutes
COOLING_DELAY_SECONDS = 3 * 60

ET = ZoneInfo("America/New_York")
UPLOAD_HOURS = (8,)
UPLOAD_MINUTE = 0
ENV_PATH = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))

WATERMARK_GAP = 10
