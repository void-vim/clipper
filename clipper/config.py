import os

WHISPER_MODEL = "medium"
DEBUG = False  # when False, temp .ass file is deleted after render
WORDS_PER_CHUNK = 3  # 3-4 words visible at once
HOOK_FONTSIZE = 80
WATERMARK_TEXT = "uncookedtakes"
FONT_NAME = "Anton"  # must match font's internal name, not filename
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "font")
BACKGROUND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input", "background")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
