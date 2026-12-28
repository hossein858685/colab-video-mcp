---
name: telegram-video-delivery
description: Send the final rendered MP4 video (plus optional caption, thumbnail, and metadata) to the user via Telegram Bot API. Use as the delivery step right after final-render-mastering verifies master_1080p.mp4.
---

# Telegram Video Delivery

Deliver the verified final render (`final/master_1080p.mp4`) directly to the user's Telegram chat using the Bot API.

## 1. Environment Variables (Never Hardcode Secrets)

Read credentials strictly from environment variables—never print, log, echo, or commit token values:

| Variable | Required | Notes |
| :--- | :---: | :--- |
| `TELEGRAM_BOT_TOKEN` or `TG_BOT_TOKEN` | Yes | Bot token from BotFather (`send_telegram_video.py` checks `TELEGRAM_BOT_TOKEN` first, then `TG_BOT_TOKEN`) |
| `TELEGRAM_CHAT_ID` | Yes | Target user/group/channel numeric chat ID |
| `TELEGRAM_API_BASE` | No | Default: `https://api.telegram.org` (**50 MB** limit). Set to your self-hosted **Local Bot API Server** URL (e.g., `http://127.0.0.1:8081`) to send files up to **2000 MB (~2 GB)**. |

If `TELEGRAM_CHAT_ID` is unknown, send any message to the bot in Telegram, then read `result[-1].message.chat.id` from `getUpdates` without printing the token.

## 2. Send the Final Video

Run the bundled script (uses Python standard library + `curl` + `ffprobe`, zero extra pip packages required):

```bash
python3 .agents/skills/telegram-video-delivery/scripts/send_telegram_video.py \
  final/master_1080p.mp4 \
  --caption "خروجی نهایی آماده شد 🎬"
```

Optional flags:
- `--chat-id <ID>` — Override `TELEGRAM_CHAT_ID` env var.
- `--api-base <URL>` — Override `TELEGRAM_API_BASE` (use a Local Bot API Server for uploads up to **2 GB**).
- `--thumb path/to/cover.jpg` — Attach a custom cover/thumbnail JPEG.
- `--auto-thumb` — Auto-extract a cover JPEG frame via `ffmpeg` (cleaned up automatically after upload).
- `--document` — Send as uncompressed file (`sendDocument`) instead of streaming video (`sendVideo`).
- `--silent` — Send without notification sound.
- `--timeout <SEC>` — Upload timeout in seconds (default: `600` cloud / `1800` Local Bot API for up to 2 GB).
- `--dry-run` — Validate file existence, size, limit mode, caption length, and `ffprobe` metadata without uploading.

The script automatically:
1. Probes `width`, `height`, and `duration` with `ffprobe` so Telegram renders the inline player at the exact aspect ratio (e.g., 9:16 vertical).
2. Passes `supports_streaming=true` for instant playback, uses `--form-string` for all text fields (preventing `@`/`<` local-file parsing), and hides the bot token URL from process listings (`ps` / `/proc`) using `curl --config -` over `stdin`.
3. Validates `caption ≤ 1024 chars` and thumbnail existence before uploading, retries transient network errors (`--connect-timeout 15 --retry 2`), and warns if plain `http://` is used with a non-loopback server.
4. Enforces **50 MB** on standard `api.telegram.org` (normalized scheme/host/port) or **2000 MB (~2 GB)** when `TELEGRAM_API_BASE` / `--api-base` points to a Local Bot API Server.
5. Prints only the sanitized result (`ok`, `message_id`, file size)—never the bot token.

## 3. Handling Large Files (> 50 MB)

You have two options when `final/master_1080p.mp4` exceeds 50 MB:

### Option A — Send Full Quality (Up to 2 GB) via Local Bot API Server
Standard `api.telegram.org` caps bot uploads at **50 MB**, whereas Telegram's official self-hosted **Local Bot API Server** (`telegram-bot-api`) allows uploads up to **2000 MB (~2 GB)**:

```bash
TELEGRAM_API_BASE="http://127.0.0.1:8081" \
python3 .agents/skills/telegram-video-delivery/scripts/send_telegram_video.py \
  final/master_1080p.mp4 \
  --caption "نسخه مستر بدون افت کیفیت 🎬"
```

*(Note: Alternatively, MTProto userbot clients such as Telethon/Pyrogram also support up to 2 GB.)*

### Option B — Compress a Delivery Copy (≤ 50 MB for Standard Cloud Bot API)
Keep `final/master_1080p.mp4` untouched as the archive master and create a Telegram-optimized delivery copy:

```bash
ffmpeg -hide_banner -y -i final/master_1080p.mp4 \
  -c:v libx264 -profile:v high -crf 24 -maxrate 4M -bufsize 8M -preset medium -pix_fmt yuv420p \
  -c:a aac -b:a 128k -movflags +faststart \
  final/master_telegram.mp4
```

Then send `final/master_telegram.mp4` via `send_telegram_video.py`.

## 4. Verification Gate

Confirm the script exits with code `0` and reports `"ok": true` with a valid `message_id`. Report the delivered filename, duration, resolution, size in MB, and `message_id` to the user.
