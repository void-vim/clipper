# clipper-podcast

Generate vertical short clips from podcast video and schedule them to YouTube and Meta (Facebook/Instagram).

## Mode
| Mode | Composition | Banner | Hook |
| --- | --- | --- | --- |
| `normal` | Blurred/darkened `1080x1920` background with `1620px`-wide centered foreground | Yes | Top of foreground |
| `streamer` | `1080x960` gameplay stacked over `1080x960` cropped facecam | No | No (karaoke centered) |
| `full-landscape` | Letterboxed `1080x1920` canvas with black padding | Yes | Top of foreground |
| `full-portrait` | `1080x1920` center-cropped fill | No | No |

## CLI Flags

| Flag | Type | Description |
| :--- | :--- | :--- |
| `--input` | `str` | Path to source podcast/video file (optional if provided in `input/batch.json`) |
| `--clip` | `str` | Clip range as `"start end"` in seconds, e.g. `--clip "155.16 188.46"` |
| `--hook` | `str` | Headline text shown top-center for the whole clip |
| `--mode` | `choice` | Rendering layout mode: `normal` (default), `streamer`, `full-landscape`, `full-portrait` |
| `--facecam-crop` | `4 floats` | Normalized facecam crop coordinates `X Y W H` (`0.0-1.0`) for `streamer` mode |
| `--banner` | `str` | Path to optional banner image (`normal` / `full-landscape` modes) |
| `--watermark` | `str` | Path to optional watermark media (image/mp4) or fallback text |
| `--skip-transcribe` | `flag` | Skip transcription (uses cached transcript or renders without subtitles) |
| `--upload` | `flag` | Schedule rendered clips to YouTube and Meta at 08:00 AM ET |
| `--now` | `flag` | Schedule for today (or tomorrow if time passed) instead of usual queue |

## Install

```bash
nix shell
```

## Commands

```bash
# Generate clips from batch.json
python -m clipper

# Schedule all rendered clips to YouTube + Meta (08:00 AM ET)
python -m clipper.upload

# Schedule all rendered clips to YouTube + Meta (05:00 PM ET)
python -m clipper.upload --date # Schedule today at 5PM
python -m clipper.upload --date 2026-01-26 # Schedule start at date 26 5pm
```

## Upload Configuration

Copy `example.env` to `.env` and fill in:
