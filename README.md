# clipper-podcast

Generate vertical short clips from podcast video + background footage. Fully offline.

## Install

```bash
nix develop  # or: pip install -r shell.nix
```

## Commands

```bash
# Transcribe only
python -m clipper --input podcast.mp4

# Render single clip
python -m clipper --input podcast.mp4 --bg bg.mp4 --clip "155.16 188.46"

# With custom hook text
python -m clipper --input podcast.mp4 --bg bg.mp4 --clip "155.16 188.46" --hook "6ix9ine gives an unhinged speech"

# Quick test render (first N seconds)
python -m clipper --input podcast.mp4 --bg bg.mp4 --test 10

# Batch render from JSON
python -m clipper --input podcast.mp4 --bg bg.mp4 --batch

# Reuse existing transcript
python -m clipper --input podcast.mp4 --bg bg.mp4 --transcript --clip "155.16 188.46"
```

## Options

| Flag | Description |
|------|-------------|
| `--input` | Source podcast/video file (required) |
| `--bg` | Background gameplay video (required for rendering) |
| `--transcript` | Reuse existing transcript file |
| `--clip "START END"` | Clip range in seconds |
| `--test N` | Render first N seconds |
| `--batch [FILE]` | JSON array of `{"start_time","end_time","hook"}` clips |
| `--hook "TEXT"` | Headline text displayed top-center |
| `--font-dir DIR` | Directory with custom font files |
