#!/usr/bin/env python3
from __future__ import annotations

import argparse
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


def normalize_url(url: str) -> str:
    # Keep the URL mostly intact; just trim spaces
    return url.strip()


def build_ydl_opts(out_dir: Path, max_quality: bool) -> dict:
    # Minimal setup: prefer a direct mp4 if available.
    # If --max-quality is used, yt-dlp may need ffmpeg to merge streams.
    fmt = "bestvideo*+bestaudio/best" if max_quality else "best[ext=mp4]/best"

    return {
        "format": fmt,
        "merge_output_format": "mp4",
        "outtmpl": str(out_dir / "%(title)s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "quiet": False,
        "no_warnings": False,
        "restrictfilenames": False,
        "windowsfilenames": True,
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
        description="Download Instagram reels/posts locally using yt-dlp"
    )
    parser.add_argument(
        "urls",
        nargs="+",
        help="Instagram Reel/Post URL(s)",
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

        if not is_instagram_url(url):
            print(f"Skipped (not an Instagram URL): {url}", file=sys.stderr)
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
