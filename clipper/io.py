from clipper.utils import log

def get_transcript_paths(input_video: str):
    base_name = os.path.splitext(os.path.basename(input_video))[0]
    transcript_path = os.path.join("./input", f"{base_name}.txt")
    word_transcript_path = os.path.join("./input", f"{base_name}.json")
    return transcript_path, word_transcript_path

def load_transcript_file(path: str, test_duration: float = None) -> list:
    transcript = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or not line.startswith("["):
                continue
            try:
                time_part, text = line.split("] ", 1)
                start_str, end_str = time_part[1:].split(" - ")
                if test_duration is not None and float(start_str) > test_duration:
                    break
                transcript.append({
                    "start": float(start_str),
                    "end": float(end_str),
                    "text": text
                })
            except ValueError:
                continue
    return transcript
