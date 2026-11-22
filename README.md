# clipper-podcast

Generate vertical short clips from podcast video + background footage. Fully offline.

## Install

```bash
nix develop  # or: pip install -r shell.nix
```

## Commands

```bash
# Run batch
python -m clipper

# Transcribe only
python -m clipper --input podcast.mp4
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
