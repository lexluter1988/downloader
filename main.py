#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


def is_instagram_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
        return host.endswith("instagram.com") or host.endswith("instagr.am")
    except Exception:
        return False


def is_youtube_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
        return (
            host.endswith("youtube.com")
            or host.endswith("youtu.be")
            or host.endswith("youtube-nocookie.com")
        )
    except Exception:
        return False


def is_supported_url(url: str) -> bool:
    return is_instagram_url(url) or is_youtube_url(url)


def normalize_url(url: str) -> str:
    # Keep the URL mostly intact; just trim spaces
    return url.strip()


def format_bytes(value: int | float | None) -> str:
    if value in (None, 0):
        return "?"

    size = float(value)
    units = ["B", "KiB", "MiB", "GiB", "TiB"]

    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f}{unit}"
        size /= 1024

    return f"{size:.1f}TiB"


def render_progress_bar(percent: float, width: int = 24) -> str:
    bounded = max(0.0, min(percent, 100.0))
    filled = int(width * bounded / 100)
    return "#" * filled + "-" * (width - filled)


def make_progress_hook() -> callable:
    terminal_width = shutil.get_terminal_size(fallback=(100, 20)).columns

    def progress_hook(status: dict) -> None:
        state = status.get("status")

        if state == "downloading":
            downloaded = status.get("downloaded_bytes", 0)
            total = status.get("total_bytes") or status.get("total_bytes_estimate")
            speed = status.get("speed")
            eta = status.get("eta")

            percent = (downloaded / total * 100) if total else 0.0
            bar = render_progress_bar(percent)
            total_text = format_bytes(total)
            speed_text = format_bytes(speed)
            eta_text = f"{int(eta)}s" if eta is not None else "?"
            line = (
                f"\r[{bar}] {percent:5.1f}% "
                f"{format_bytes(downloaded)}/{total_text} "
                f"at {speed_text}/s ETA {eta_text}"
            )
            print(line[: max(terminal_width - 1, 20)], end="", file=sys.stderr, flush=True)
        elif state == "finished":
            print(file=sys.stderr)

    return progress_hook


def build_ydl_opts(out_dir: Path, max_quality: bool) -> dict:
    # Minimal setup: prefer a direct mp4 if available.
    # If --max-quality is used, yt-dlp may need ffmpeg to merge streams.
    fmt = "bestvideo*+bestaudio/best" if max_quality else "best[ext=mp4]/best"

    return {
        "format": fmt,
        "merge_output_format": "mp4",
        "outtmpl": str(out_dir / "%(title)s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": False,
        "restrictfilenames": False,
        "windowsfilenames": True,
        "progress_hooks": [make_progress_hook()],
    }


def extract_single_info(info: dict) -> dict:
    if not info:
        raise RuntimeError("No media info returned")

    if "entries" in info:
        for entry in info["entries"]:
            if entry:
                return entry
        raise RuntimeError("No downloadable entries found")

    return info


def download_url(url: str, out_dir: Path, max_quality: bool) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    ydl_opts = build_ydl_opts(out_dir, max_quality)

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        media = extract_single_info(info)

        title = media.get("title") or media.get("id") or "unknown"
        media_id = media.get("id") or "unknown"
        print(f"\nSaved: {title} [{media_id}]")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download Instagram or YouTube videos locally using yt-dlp"
    )
    parser.add_argument(
        "urls",
        nargs="+",
        help="Instagram or YouTube URL(s)",
    )
    parser.add_argument(
        "-o",
        "--out",
        default="downloads",
        help="Output directory (default: downloads)",
    )
    parser.add_argument(
        "--max-quality",
        action="store_true",
        help="Try best video+audio and merge to mp4",
    )

    args = parser.parse_args()
    out_dir = Path(args.out).expanduser().resolve()

    exit_code = 0

    for raw_url in args.urls:
        url = normalize_url(raw_url)

        if not is_supported_url(url):
            print(
                f"Skipped (unsupported URL, expected Instagram or YouTube): {url}",
                file=sys.stderr,
            )
            exit_code = 1
            continue

        try:
            download_url(url, out_dir, args.max_quality)
        except DownloadError as e:
            print(f"Download failed for {url}\n{e}", file=sys.stderr)
            exit_code = 1
        except Exception as e:
            print(f"Error for {url}\n{e}", file=sys.stderr)
            exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
