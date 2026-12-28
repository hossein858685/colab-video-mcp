# Agent Guide — `colab-video-mcp`

This repository provides a one-click Google Colab T4 + ComfyUI + Wan 2.1 (1.3B) video generator exposed via Cloudflare Tunnel and `comfyui-mcp-server`, along with a full set of production skills in `.agents/skills/`.

## Skill Routing Order

When producing a multi-shot video from start to finish, follow these skills in order:

1. **Hook & Direction:** `short-form-hook-director` — Lock the 3-second hook, editorial beat structure, VO word budget (`2–3 words/sec`), and 9:16 safe zones before generating.
2. **Style Extraction:** `reference-style-analyzer` — Analyze reference videos/images into a locked `style_bible.md`.
3. **Audio & Shot Duration:** `audio-to-shotlist` — Analyze audio pauses/beats and compute exact `4n + 1` Wan 2.1 frame counts at 16 fps (includes `scripts/analyze_audio.py`).
4. **Prompting:** `first-frame-and-i2v-prompts` — Write Stage A first-frame prompts, Stage B I2V motion prompts, or Stage C T2V fallback prompts.
5. **Generation:** `colab-video-operator` — Verify MCP connection, models/nodes, and Colab T4 limits, then generate clips sequentially into `Colab_Video_Outputs/<project>/`.
6. **Continuity & QA:** `video-continuity-and-assembly` — Enforce visual/color/direction locks, chain last frames where needed, and re-roll only weak shots.
7. **Sound Design:** `sound-design-and-sfx` — Layer ambience beds, risers, whooshes, impacts, and J/L-cuts via `ffmpeg` before final loudness mastering.
8. **Captions & RTL:** `captions-and-rtl-subtitles` — Style and burn high-retention ASS captions (with Persian RTL shaping) inside 9:16 safe zones.
9. **Final Master:** `final-render-mastering` — Normalize, stitch, unify color/grain, duck BGM under VO, master audio to `-14 LUFS`, and export 1080p H.264 MP4.
10. **Bot Delivery:** `telegram-video-delivery` — Send the verified final MP4 to the user via Telegram Bot API (`50 MB` on `api.telegram.org`, or up to `2000 MB / ~2 GB` with `TELEGRAM_API_BASE` pointing to a Local Bot API Server).

## Key Hardware Constraints

- Default `setup.sh` installs **`wan2.1_t2v_1.3B_fp16.safetensors`** (Text-to-Video), `umt5_xxl_fp8_e4m3fn_scaled.safetensors`, and `wan_2.1_vae.safetensors`.
- Free Colab T4 safe envelope: `480×832` (9:16) or `832×480` (16:9), `16 fps`, max `81` frames (`~5.0s`, always `4n + 1`), `--lowvram`.
- Check active models/nodes via MCP before assuming an I2V model is already loaded.
