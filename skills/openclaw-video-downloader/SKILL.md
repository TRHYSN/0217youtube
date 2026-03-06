---
name: openclaw-video-downloader
description: Download online videos with stable retry/sleep settings, two modes (human/ai), subtitle control, and optional local web UI. Use when asked to fetch videos from URLs, process playlists, produce watch-ready files, or prepare AI-friendly video datasets.
metadata: {"openclaw":{"emoji":"🎬","os":["darwin","linux","win32"],"requires":{"bins":["python"],"py":["yt_dlp"]}}}
---

# OpenClaw Video Downloader Skill

Run downloader tasks through bundled scripts. Prefer these scripts over rewriting long commands.

## Run Downloader

Execute:

```bash
python {baseDir}/scripts/run_download.py "<URL>" --overwrite-if-better --impersonate chrome-136 --sleep-requests 1.5 --sleep-subtitles 2 --retries 15 --retry-sleep "http:exp=1:30"
```

Use modes:
- `--mode human`: watch-ready output (video + audio + subtitle handling)
- `--mode ai`: data-oriented output (metadata and sidecar files)

Important defaults from core downloader:
- default subtitle langs: `en-US,en,en-orig`
- default `--no-playlist`; add `--playlist` explicitly when needed

## Run Web UI

Execute:

```bash
python {baseDir}/scripts/run_web_ui.py --host 127.0.0.1 --port 8000
```

Then open:

```text
http://127.0.0.1:8000
```

## Environment

The scripts resolve project root automatically.
If auto-detection fails, set:

```bash
VIDEO_DOWNLOADER_ROOT=/path/to/project
```
