import os

WHISPER_MODEL = "medium"
DEBUG = False  # when False, temp .ass file is deleted after render
WORDS_PER_CHUNK = 1  # 3-4 words visible at once
WATERMARK_TEXT = "txtfrompodcast"
FONT_NAME = "Luckiest Guy"  # must match font's internal name, not filename use `fc-scan --format "%{family}\n" input/font/LuckiestGuy.ttf`
HOOK_FONT_NAME = "Anton"
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "font")
BACKGROUND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "background")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
