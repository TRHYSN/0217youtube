#!/usr/bin/env python
"""Batch video downloader based on yt-dlp."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import os
from pathlib import Path


def load_urls_from_file(path: Path) -> list[str]:
    urls: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        urls.append(line)
    return urls


def detect_ffmpeg() -> Path | None:
    ffmpeg_in_path = shutil.which("ffmpeg")
    if ffmpeg_in_path:
        return Path(ffmpeg_in_path)

    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None

    winget_root = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
    if not winget_root.exists():
        return None

    candidates = sorted(
        winget_root.glob("yt-dlp.FFmpeg_*/*/bin/ffmpeg.exe"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def detect_ffprobe(ffmpeg_path: Path | None) -> Path | None:
    if ffmpeg_path:
        candidate = ffmpeg_path.parent / "ffprobe.exe"
        if candidate.exists():
            return candidate
    ffprobe_in_path = shutil.which("ffprobe")
    if ffprobe_in_path:
        return Path(ffprobe_in_path)
    return None


def fetch_video_meta(url: str, args: argparse.Namespace) -> tuple[str | None, int | None]:
    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--skip-download",
        "--dump-single-json",
        "--no-warnings",
        url,
    ]
    if args.cookies:
        cmd += ["--cookies", str(args.cookies)]
    if args.cookies_from_browser:
        cmd += ["--cookies-from-browser", args.cookies_from_browser]
    if args.impersonate:
        cmd += ["--impersonate", args.impersonate]
    if args.proxy:
        cmd += ["--proxy", args.proxy]

    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not result.stdout.strip():
        return None, None

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None, None

    video_id = data.get("id")
    formats = data.get("formats") or []
    heights: list[int] = []
    for f in formats:
        if f.get("vcodec") in (None, "none"):
            continue
        height = f.get("height")
        if not isinstance(height, int):
            continue

        if args.mode == "human":
            # Human mode targets widely playable mp4 tracks.
            if f.get("ext") == "mp4":
                heights.append(height)
        else:
            heights.append(height)

    if not heights:
        heights = [
            f.get("height")
            for f in formats
            if f.get("vcodec") not in (None, "none") and isinstance(f.get("height"), int)
        ]
    if args.max_height and args.max_height > 0:
        heights = [h for h in heights if h <= args.max_height]
    best_height = max(heights) if heights else None
    return video_id, best_height


def find_existing_video_file(outdir: Path, video_id: str) -> Path | None:
    if not outdir.exists():
        return None

    exts = {".mp4", ".mkv", ".webm", ".mov"}
    token = f"[{video_id}]."
    matches: list[Path] = []
    for path in outdir.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in exts:
            continue
        if token in path.name:
            matches.append(path)
    if not matches:
        return None
    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0]


def probe_video_height(ffprobe_path: Path, file_path: Path) -> int | None:
    cmd = [
        str(ffprobe_path),
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=height",
        "-of",
        "csv=p=0",
        str(file_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return None
    raw = result.stdout.strip()
    if not raw:
        return None
    try:
        return int(raw.splitlines()[0].strip())
    except ValueError:
        return None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download videos/audio by URL(s) using yt-dlp."
    )
    parser.add_argument("urls", nargs="*", help="One or more video/page URLs.")
    parser.add_argument(
        "-i",
        "--input-file",
        type=Path,
        help="Text file with one URL per line. Lines starting with # are ignored.",
    )
    parser.add_argument(
        "-o",
        "--outdir",
        type=Path,
        default=Path("downloads"),
        help="Output directory (default: downloads).",
    )
    parser.add_argument(
        "--mode",
        choices=("human", "ai"),
        default="human",
        help="Preset mode: human (watch-ready mp4 + subtitles) or ai (raw quality + sidecar data).",
    )
    parser.add_argument(
        "--playlist",
        action="store_true",
        help="Treat URL as playlist/channel and download matching entries.",
    )
    parser.add_argument(
        "--audio-only",
        action="store_true",
        help="Extract audio only (mp3).",
    )
    parser.add_argument(
        "--max-height",
        type=int,
        help="Limit max video height, e.g. 1080/1440. Default is highest available.",
    )
    parser.add_argument(
        "--subs",
        action="store_true",
        help="Download subtitles (manual + auto) and embed when possible.",
    )
    parser.add_argument(
        "--no-auto-subs",
        action="store_true",
        help="Do not download auto-generated subtitles when --subs is enabled.",
    )
    parser.add_argument(
        "--sub-langs",
        default=None,
        help="Subtitle language codes for yt-dlp, e.g. en,en-US,en.* (default: en-US,en,en-orig).",
    )
    parser.add_argument(
        "--metadata",
        action="store_true",
        help="Save info json and thumbnail.",
    )
    parser.add_argument(
        "--cookies",
        type=Path,
        help="Path to cookies file (Netscape format) for private/age-restricted pages.",
    )
    parser.add_argument(
        "--cookies-from-browser",
        help="Load cookies from browser, e.g. edge/chrome/firefox.",
    )
    parser.add_argument(
        "--impersonate",
        help="Impersonate a browser client, e.g. chrome-136/edge-101.",
    )
    parser.add_argument(
        "--sleep-requests",
        type=float,
        help="Seconds to sleep between HTTP requests.",
    )
    parser.add_argument(
        "--sleep-subtitles",
        type=float,
        help="Seconds to sleep before downloading each subtitle track.",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=10,
        help="Retry count for transient network errors (default: 10).",
    )
    parser.add_argument(
        "--retry-sleep",
        default="http:exp=1:20",
        help='Retry backoff expression (default: "http:exp=1:20").',
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Only fetch subtitles/metadata; skip media download.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing files instead of resuming/skipping.",
    )
    parser.add_argument(
        "--overwrite-if-better",
        action="store_true",
        help="Only overwrite when existing video resolution is lower than current best available.",
    )
    parser.add_argument("--proxy", help="Proxy URL, e.g. http://127.0.0.1:7890")
    return parser.parse_args()


def build_command(args: argparse.Namespace, urls: list[str]) -> list[str]:
    ffmpeg_path = detect_ffmpeg()
    has_ffmpeg = ffmpeg_path is not None

    def apply_height(selector: str) -> str:
        if args.max_height and args.max_height > 0:
            return f"{selector}[height<={args.max_height}]"
        return selector

    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--ignore-errors",
        "--no-abort-on-error",
        "--newline",
        "-P",
        str(args.outdir),
        "-o",
        "%(uploader)s/%(title)s [%(id)s].%(ext)s",
        "--retries",
        str(args.retries),
        "--retry-sleep",
        args.retry_sleep,
    ]
    cmd += ["--yes-playlist" if args.playlist else "--no-playlist"]
    if ffmpeg_path:
        cmd += ["--ffmpeg-location", str(ffmpeg_path.parent)]
    if args.overwrite:
        cmd += ["--force-overwrites"]

    if args.skip_download:
        cmd += ["--skip-download"]
    elif args.audio_only:
        cmd += ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0"]
    else:
        b_any = apply_height("b")
        if args.mode == "human":
            b_mp4 = apply_height("b[ext=mp4]")
            if has_ffmpeg:
                v_mp4 = apply_height("bv*[ext=mp4]")
                v_any = apply_height("bv*")
                # Prefer mp4 video + m4a audio to avoid Opus playback issues in common players.
                format_selector = (
                    f"{v_mp4}+ba[ext=m4a]/"
                    f"{b_mp4}/"
                    f"{v_any}+ba[ext=m4a]/"
                    f"{b_any}"
                )
            else:
                format_selector = f"{b_mp4}/{b_any}"
        else:
            format_selector = f"{apply_height('bv*')}+ba/{b_any}" if has_ffmpeg else b_any

        cmd += ["-f", format_selector]
        if has_ffmpeg:
            cmd += ["--merge-output-format", "mp4" if args.mode == "human" else "mkv"]

    subs_enabled = args.subs or args.mode in {"human", "ai"}
    if subs_enabled:
        sub_langs = args.sub_langs or "en-US,en,en-orig"
        cmd += ["--write-subs"]
        if not args.no_auto_subs:
            cmd += ["--write-auto-subs"]
        cmd += ["--sub-langs", sub_langs]
        if args.mode == "human" and not args.skip_download:
            cmd += ["--embed-subs"]

    metadata_enabled = args.metadata or args.mode == "ai"
    if metadata_enabled:
        cmd += ["--write-info-json", "--write-thumbnail"]
    if args.mode == "ai":
        cmd += ["--write-description"]

    if args.cookies:
        cmd += ["--cookies", str(args.cookies)]

    if args.cookies_from_browser:
        cmd += ["--cookies-from-browser", args.cookies_from_browser]

    if args.impersonate:
        cmd += ["--impersonate", args.impersonate]

    if args.sleep_requests is not None:
        cmd += ["--sleep-requests", str(args.sleep_requests)]

    if args.sleep_subtitles is not None:
        cmd += ["--sleep-subtitles", str(args.sleep_subtitles)]

    if args.proxy:
        cmd += ["--proxy", args.proxy]

    cmd.extend(urls)
    return cmd


def main() -> int:
    args = parse_args()
    urls = list(args.urls)
    ffmpeg_path = detect_ffmpeg()
    ffprobe_path = detect_ffprobe(ffmpeg_path)
    has_ffmpeg = ffmpeg_path is not None

    if args.input_file:
        if not args.input_file.exists():
            print(f"[error] input file not found: {args.input_file}")
            return 2
        urls.extend(load_urls_from_file(args.input_file))

    urls = list(dict.fromkeys(urls))
    if not urls:
        print("[error] no URLs provided. Use positional URLs or --input-file.")
        return 2

    if args.max_height is not None and args.max_height <= 0:
        print("[error] --max-height must be a positive integer, e.g. 1080.")
        return 2

    if args.audio_only and args.skip_download:
        print("[error] --audio-only cannot be used with --skip-download.")
        return 2

    if args.overwrite and args.overwrite_if_better:
        print("[error] use either --overwrite or --overwrite-if-better, not both.")
        return 2

    if not has_ffmpeg:
        print("[warn] ffmpeg not found in PATH.")
        print("[warn] video mode may fallback to lower compatibility formats; mp3/subtitle embedding may fail.")
    else:
        print(f"[info] ffmpeg detected: {ffmpeg_path}")

    if args.overwrite_if_better and not args.skip_download and not args.audio_only:
        if not ffprobe_path:
            print("[warn] ffprobe not found; cannot compare existing resolution. Fallback to no overwrite.")
        else:
            filtered_urls: list[str] = []
            need_force_overwrite = False
            for url in urls:
                video_id, best_height = fetch_video_meta(url, args)
                if not video_id or not best_height:
                    filtered_urls.append(url)
                    continue

                existing = find_existing_video_file(args.outdir, video_id)
                if not existing:
                    filtered_urls.append(url)
                    continue

                existing_height = probe_video_height(ffprobe_path, existing)
                if existing_height is not None and existing_height >= best_height:
                    print(
                        f"[info] skip {video_id}: existing {existing_height}p >= best {best_height}p"
                    )
                    continue

                print(
                    f"[info] refresh {video_id}: existing {existing_height or 'unknown'}p < best {best_height}p"
                )
                filtered_urls.append(url)
                need_force_overwrite = True

            urls = filtered_urls
            if not urls:
                print("[info] all targets are already best quality; nothing to do.")
                return 0
            if need_force_overwrite:
                args.overwrite = True

    args.outdir.mkdir(parents=True, exist_ok=True)
    cmd = build_command(args, urls)
    print("[info] running:", " ".join(cmd))
    result = subprocess.run(cmd, check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
