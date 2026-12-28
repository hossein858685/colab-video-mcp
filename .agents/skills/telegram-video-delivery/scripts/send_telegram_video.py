#!/usr/bin/env python3
"""Send a rendered video to Telegram via Bot API without exposing the token.

Reads TELEGRAM_BOT_TOKEN (or TG_BOT_TOKEN) and TELEGRAM_CHAT_ID from the
environment. Uses ffprobe for width/height/duration metadata and curl for
reliable multipart upload with streaming support.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

MAX_STANDARD_API_BYTES = 50 * 1024 * 1024       # 50 MB on api.telegram.org
MAX_LOCAL_API_BYTES = 2000 * 1024 * 1024        # 2000 MB (~2 GB) on Local Bot API Server
DEFAULT_API_BASE = "https://api.telegram.org"


def probe_video(video_path: Path) -> dict:
    """Return width, height, and integer duration using ffprobe if available."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height:format=duration",
        "-of",
        "json",
        str(video_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        stream = (data.get("streams") or [{}])[0]
        fmt = data.get("format") or {}
        info = {}
        if stream.get("width"):
            info["width"] = int(stream["width"])
        if stream.get("height"):
            info["height"] = int(stream["height"])
        if fmt.get("duration"):
            info["duration"] = max(1, round(float(fmt["duration"])))
        return info
    except (FileNotFoundError, subprocess.CalledProcessError, json.JSONDecodeError, ValueError):
        return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a final rendered video via Telegram Bot API.")
    parser.add_argument("video", type=Path, help="Path to the MP4 video file")
    parser.add_argument("--chat-id", default=os.environ.get("TELEGRAM_CHAT_ID", ""), help="Target Telegram chat ID")
    parser.add_argument(
        "--api-base",
        default=os.environ.get("TELEGRAM_API_BASE", DEFAULT_API_BASE),
        help="Bot API base URL (default: https://api.telegram.org; set local server URL for up to 2 GB)",
    )
    parser.add_argument("--caption", default="", help="Optional caption text")
    parser.add_argument("--thumb", type=Path, default=None, help="Optional JPEG thumbnail path")
    parser.add_argument("--document", action="store_true", help="Send as document instead of streaming video")
    parser.add_argument("--silent", action="store_true", help="Disable notification sound")
    parser.add_argument("--dry-run", action="store_true", help="Validate file and metadata without uploading")
    args = parser.parse_args()

    if not args.video.is_file():
        print(f"Error: video file not found: {args.video}", file=sys.stderr)
        return 1

    api_base = args.api_base.rstrip("/")
    is_local_api = api_base != DEFAULT_API_BASE
    max_bytes = MAX_LOCAL_API_BYTES if is_local_api else MAX_STANDARD_API_BYTES
    limit_label = "2000 MB (Local Bot API)" if is_local_api else "50 MB (standard api.telegram.org)"

    size_bytes = args.video.stat().st_size
    size_mb = size_bytes / (1024 * 1024)
    meta = probe_video(args.video)

    if size_bytes > max_bytes:
        print(
            f"Error: {args.video.name} is {size_mb:.2f} MB, which exceeds the {limit_label} limit. "
            "Use a Local Bot API Server (TELEGRAM_API_BASE) for files up to 2 GB, or compress a delivery copy.",
            file=sys.stderr,
        )
        return 2

    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "file": args.video.name,
                    "size_mb": round(size_mb, 2),
                    "api_mode": "local_2gb" if is_local_api else "standard_50mb",
                    **meta,
                },
                ensure_ascii=False,
            )
        )
        return 0

    token = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TG_BOT_TOKEN")
    if not token:
        print("Error: set TELEGRAM_BOT_TOKEN or TG_BOT_TOKEN in the environment.", file=sys.stderr)
        return 1

    if not args.chat_id:
        print("Error: set TELEGRAM_CHAT_ID or pass --chat-id.", file=sys.stderr)
        return 1

    method = "sendDocument" if args.document else "sendVideo"
    field = "document" if args.document else "video"
    url = f"{api_base}/bot{token}/{method}"

    curl_cmd = [
        "curl",
        "-sS",
        "-X",
        "POST",
        url,
        "-F",
        f"chat_id={args.chat_id}",
        "-F",
        f"{field}=@{args.video}",
    ]

    if not args.document:
        curl_cmd += ["-F", "supports_streaming=true"]
        for key in ("width", "height", "duration"):
            if key in meta:
                curl_cmd += ["-F", f"{key}={meta[key]}"]

    if args.caption:
        curl_cmd += ["-F", f"caption={args.caption}"]
    if args.thumb and args.thumb.is_file():
        curl_cmd += ["-F", f"thumbnail=@{args.thumb}"]
    if args.silent:
        curl_cmd += ["-F", "disable_notification=true"]

    try:
        res = subprocess.run(curl_cmd, capture_output=True, text=True)
    except FileNotFoundError:
        print("Error: curl is required but not found on PATH.", file=sys.stderr)
        return 1

    if res.returncode != 0:
        # Never print curl_cmd because it contains the bot token URL.
        print(f"Error: curl failed with exit code {res.returncode}: {res.stderr.strip()}", file=sys.stderr)
        return 1

    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        print("Error: unexpected non-JSON response from Telegram API.", file=sys.stderr)
        return 1

    if not data.get("ok"):
        desc = data.get("description", "unknown error")
        code = data.get("error_code", "")
        print(f"Error: Telegram API rejected request ({code}): {desc}", file=sys.stderr)
        return 1

    msg = data.get("result") or {}
    summary = {
        "ok": True,
        "method": method,
        "message_id": msg.get("message_id"),
        "file": args.video.name,
        "size_mb": round(size_mb, 2),
        **meta,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
