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
- `--document` — Send as uncompressed file (`sendDocument`) instead of streaming video (`sendVideo`).
- `--thumb path/to/cover.jpg` — Attach a custom cover/thumbnail JPEG.
- `--silent` — Send without notification sound.
- `--dry-run` — Validate file existence, size, and `ffprobe` metadata without uploading.

The script automatically:
1. Probes `width`, `height`, and `duration` with `ffprobe` so Telegram renders the inline player at the exact aspect ratio (e.g., 9:16 vertical).
2. Passes `supports_streaming=true` for instant playback.
3. Checks the **50 MB standard Telegram Bot API upload limit** and reports clearly if compression is needed before uploading.
4. Prints only the sanitized result (`ok`, `message_id`, file size)—never the bot token.

## 3. Handling Files Larger Than 50 MB

Standard Telegram Bot API `sendVideo` rejects files over **50 MB**. If the final 1080p master exceeds 48 MB, create a Telegram-optimized delivery copy (keep `final/master_1080p.mp4` untouched as the archive master):

```bash
ffmpeg -hide_banner -y -i final/master_1080p.mp4 \
  -c:v libx264 -profile:v high -crf 24 -maxrate 4M -bufsize 8M -preset medium -pix_fmt yuv420p \
  -c:a aac -b:a 128k -movflags +faststart \
  final/master_telegram.mp4
```

Then send `final/master_telegram.mp4` via `send_telegram_video.py`.

## 4. Verification Gate

Confirm the script exits with code `0` and reports `"ok": true` with a valid `message_id`. Report the delivered filename, duration, resolution, size in MB, and `message_id` to the user.
