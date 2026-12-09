# clipper-podcast

Generate vertical short clips from podcast video and schedule them to YouTube and Meta (Facebook/Instagram).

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

```bash
# YouTube (file-based)
# Place client_secret.json in project root
# YT_CLIENT_SECRET=client_secret.json
# YT_TOKEN_PATH=token.json

# Meta (Facebook + Instagram)
META_PAGE_TOKEN=your_page_token
IG_ACCOUNT_ID=your_ig_business_id
META_API_VERSION=v27.0

```

## TODO
- make hook have a border white
- mode full -> full-landscape 
- new mode full-portrait (take the center)
