#!/usr/bin/env python3
"""Send a rendered video to Telegram via Bot API without exposing the token.

Reads TELEGRAM_BOT_TOKEN (or TG_BOT_TOKEN), TELEGRAM_CHAT_ID, and optional
TELEGRAM_API_BASE from the environment. Passes the bot endpoint URL to curl
via stdin (--config -) so the token never appears in process listings.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

MAX_STANDARD_API_BYTES = 50 * 1024 * 1024       # 50 MB on api.telegram.org
MAX_LOCAL_API_BYTES = 2000 * 1024 * 1024        # 2000 MB (~2 GB) on Local Bot API Server
MAX_CAPTION_CHARS = 1024
DEFAULT_API_BASE = "https://api.telegram.org"


def is_standard_telegram_api(parsed) -> bool:
    """Return True when parsed URL points to Telegram's standard 50 MB cloud API."""
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    port = parsed.port if parsed.port is not None else (443 if scheme == "https" else 80)
    return scheme == "https" and host == "api.telegram.org" and port == 443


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


def extract_thumbnail(video_path: Path, dest_jpg: Path, duration: int | None) -> bool:
    """Extract a clean JPEG thumbnail frame (max 320px wide) using ffmpeg."""
    seek_sec = 0.5 if not duration or duration >= 2 else 0.0
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        str(seek_sec),
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-vf",
        "scale='min(320,iw)':-2",
        "-q:v",
        "4",
        str(dest_jpg),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True)
        return res.returncode == 0 and dest_jpg.is_file() and dest_jpg.stat().st_size > 0
    except FileNotFoundError:
        return False


def escape_curl_config(value: str) -> str:
    """Escape a value for double-quoted curl --config syntax."""
    if "\r" in value or "\n" in value:
        raise ValueError("URL/token must not contain newline characters.")
    return value.replace("\\", "\\\\").replace('"', '\\"')


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a final rendered video via Telegram Bot API.")
    parser.add_argument("video", type=Path, help="Path to the MP4 video file")
    parser.add_argument("--chat-id", default=os.environ.get("TELEGRAM_CHAT_ID", ""), help="Target Telegram chat ID")
    parser.add_argument(
        "--api-base",
        default=os.environ.get("TELEGRAM_API_BASE", DEFAULT_API_BASE),
        help="Bot API base URL (default: https://api.telegram.org; set local server URL for up to 2 GB)",
    )
    parser.add_argument("--caption", default="", help="Optional caption text (max 1024 chars)")
    parser.add_argument("--thumb", type=Path, default=None, help="Optional JPEG thumbnail path")
    parser.add_argument("--auto-thumb", action="store_true", help="Auto-generate a JPEG cover frame via ffmpeg")
    parser.add_argument("--document", action="store_true", help="Send as document instead of streaming video")
    parser.add_argument("--silent", action="store_true", help="Disable notification sound")
    parser.add_argument("--timeout", type=int, default=None, help="Upload max-time in seconds (default: 600 cloud / 1800 local)")
    parser.add_argument("--dry-run", action="store_true", help="Validate file and metadata without uploading")
    args = parser.parse_args()

    if not args.video.is_file():
        print(f"Error: video file not found: {args.video}", file=sys.stderr)
        return 1

    if args.thumb is not None and not args.thumb.is_file():
        print(f"Error: thumbnail file not found: {args.thumb}", file=sys.stderr)
        return 1

    if len(args.caption) > MAX_CAPTION_CHARS:
        print(
            f"Error: caption length {len(args.caption)} exceeds Telegram's {MAX_CAPTION_CHARS}-character limit.",
            file=sys.stderr,
        )
        return 1

    if any(ch in str(args.video) for ch in (";", ",")) or (args.thumb and any(ch in str(args.thumb) for ch in (";", ","))):
        print("Error: file paths passed to curl -F must not contain ';' or ','. Rename the file first.", file=sys.stderr)
        return 1

    api_base = args.api_base.rstrip("/")
    parsed = urlparse(api_base)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        print(f"Error: invalid API base URL: {api_base}", file=sys.stderr)
        return 1

    is_local_api = not is_standard_telegram_api(parsed)
    if parsed.scheme.lower() == "http" and (parsed.hostname or "").lower() not in ("127.0.0.1", "localhost", "::1"):
        print(
            f"Warning: using unencrypted http:// to non-loopback host '{parsed.hostname}' sends the bot token in cleartext.",
            file=sys.stderr,
        )

    max_bytes = MAX_LOCAL_API_BYTES if is_local_api else MAX_STANDARD_API_BYTES
    limit_label = "2000 MB (Local Bot API)" if is_local_api else "50 MB (standard api.telegram.org)"
    max_time = args.timeout if args.timeout is not None else (1800 if is_local_api else 600)
    if max_time <= 0:
        print("Error: --timeout must be > 0.", file=sys.stderr)
        return 1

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
                    "timeout_sec": max_time,
                    "auto_thumb": bool(args.auto_thumb and not args.thumb and not args.document),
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

    temp_thumb_path: Path | None = None
    thumb_path = args.thumb

    try:
        if args.auto_thumb and not thumb_path and not args.document:
            fd, raw_path = tempfile.mkstemp(prefix="tg_thumb_", suffix=".jpg")
            os.close(fd)
            candidate = Path(raw_path)
            if extract_thumbnail(args.video, candidate, meta.get("duration")):
                temp_thumb_path = candidate
                thumb_path = candidate
            else:
                candidate.unlink(missing_ok=True)

        # Keep URL (which contains the bot token) out of argv / ps listings.
        try:
            curl_config = f'url = "{escape_curl_config(url)}"\n'
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        curl_cmd = [
            "curl",
            "-sS",
            "--config",
            "-",
            "--connect-timeout",
            "15",
            "--max-time",
            str(max_time),
            "--retry",
            "2",
            "--retry-delay",
            "3",
            "-X",
            "POST",
            "--form-string",
            f"chat_id={args.chat_id}",
            "-F",
            f"{field}=@{args.video}",
        ]

        if not args.document:
            curl_cmd += ["--form-string", "supports_streaming=true"]
            for key in ("width", "height", "duration"):
                if key in meta:
                    curl_cmd += ["--form-string", f"{key}={meta[key]}"]

        if args.caption:
            curl_cmd += ["--form-string", f"caption={args.caption}"]
        if thumb_path:
            curl_cmd += ["-F", f"thumbnail=@{thumb_path}"]
        if args.silent:
            curl_cmd += ["--form-string", "disable_notification=true"]

        try:
            res = subprocess.run(curl_cmd, input=curl_config, capture_output=True, text=True)
        except FileNotFoundError:
            print("Error: curl is required but not found on PATH.", file=sys.stderr)
            return 1
    finally:
        if temp_thumb_path:
            temp_thumb_path.unlink(missing_ok=True)

    if res.returncode != 0:
        safe_err = res.stderr.replace(token, "***REDACTED***").strip()
        print(f"Error: curl failed with exit code {res.returncode}: {safe_err}", file=sys.stderr)
        return 1

    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        print("Error: unexpected non-JSON response from Telegram API.", file=sys.stderr)
        return 1

    if not data.get("ok"):
        desc = str(data.get("description", "unknown error")).replace(token, "***REDACTED***")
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
        "api_mode": "local_2gb" if is_local_api else "standard_50mb",
        **meta,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
