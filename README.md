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

# Schedule with custom title/tags (optional upload.json)
cp upload.json.example upload.json
python -m clipper.upload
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
META_API_VERSION=v25.0

# Optional: skip dates already manually scheduled
UPLOAD_START_DATE=2026-12-01
```
