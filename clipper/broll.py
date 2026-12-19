import os
import re

from clipper.config import STICKER_DIR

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
