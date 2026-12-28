# Agent Guide — `colab-video-mcp`

This repository provides a one-click Google Colab **Tesla T4** + **ComfyUI** + **Wan 2.1 (1.3B) / Wan 2.2 TI2V-5B GGUF** video generator exposed via Cloudflare Tunnel and MCP, along with ready-to-use API workflows in `workflows/` and 10 production skills in `.agents/skills/`.

## Skill Routing Order

When producing a multi-shot video from start to finish, follow these skills in order:

1. **Hook & Direction:** `short-form-hook-director` — Lock the 3-second hook, editorial beat structure, VO word budget (`2–3 words/sec`), and 9:16 safe zones before generating.
2. **Style Extraction:** `reference-style-analyzer` — Analyze reference videos/images into a locked `style_bible.md`.
3. **Audio & Shot Duration:** `audio-to-shotlist` — Analyze audio pauses/beats (`--mode auto|silence|music`, `--highpass 80`, `--fps 16|24`) and compute exact `4n + 1` frame counts (`scripts/analyze_audio.py`).
4. **Prompting:** `first-frame-and-i2v-prompts` — Write Stage A first-frame prompts, Stage B I2V motion prompts (for `wan22_ti2v_5b_gguf`), or Stage C T2V prompts (for `wan21_1.3b`).
5. **Generation:** `colab-video-operator` — Verify MCP connection, active model/VAE pairing, and Turing T4 limits via target `/system_stats`, then generate clips sequentially into `Colab_Video_Outputs/<project>/`.
6. **Continuity & QA:** `video-continuity-and-assembly` — Enforce visual/color/direction locks, avoid >4–6 hop chaining drift, and re-roll only weak shots.
7. **Sound Design:** `sound-design-and-sfx` — Layer ambience beds, risers, whooshes, impacts, and J/L-cuts via `ffmpeg` before final loudness mastering.
8. **Captions & RTL:** `captions-and-rtl-subtitles` — Style and burn high-retention ASS captions (with Persian RTL shaping and `Vazirmatn` font) inside 9:16 safe zones.
9. **Final Master:** `final-render-mastering` — Normalize, stitch, unify color/grain, duck BGM under VO, apply **two-pass** `-14 LUFS` `loudnorm` (`-ar 48000`), and export BT.709 1080p H.264 MP4.
10. **Bot Delivery:** `telegram-video-delivery` — Send the verified final MP4 via Telegram Bot API (`50 MB` on `api.telegram.org`, or up to `2000 MB / ~2 GB` with `TELEGRAM_API_BASE` pointing to a Local Bot API Server; token via `curl --config -` stdin, text fields via `--form-string`).

## Key Hardware & Architecture Constraints

- **Turing T4 (`sm_75`) limits:** 15–16 GB VRAM, ~12 GB RAM, native **FP16/INT8** (no native BF16 or FP8 Tensor Cores). Default `setup.sh` uses `umt5-xxl-encoder-Q5_K_M.gguf` (`CLIPLoaderGGUF`, `type=wan`) to protect 12 GB RAM.
- **Model/VAE/FPS pairings (never mix!):**
  - `MODEL_PROFILE=wan21_1.3b` (default): `wan2.1_t2v_1.3B_fp16.safetensors` + **`wan_2.1_vae.safetensors`** (16-ch) @ **`16 fps`**, max `81` frames (`~5.06s`).
  - `MODEL_PROFILE=wan22_ti2v_5b_gguf` (hybrid T2V + I2V): `Wan2.2-TI2V-5B-Q4_K_M.gguf` (`3.43 GB`, or `Q6_K`) + **`wan2.2_vae.safetensors`** (48-ch) @ **`24 fps`**, max `121` frames (`~5.04s`).
- **DynamicVRAM note:** `--lowvram` is inert when DynamicVRAM is active; `run.ipynb` uses `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` and `--vram-headroom 1.0`.
- **Safe envelope (multiples of 32, `4n + 1`):** `480×832` (9:16), `832×480` (16:9), or `640×640` (1:1 — `624×624` violates `Wan22ImageToVideoLatent` `step: 32`).
- **Security:** `trycloudflare.com` URLs are unauthenticated and public; keep ComfyUI bound to `127.0.0.1` and never pass secrets in ComfyUI launch args. Cell 3 auto-restarts `cloudflared` on drops without killing ComfyUI.

## Approval Mode & Bundled Scripts

- **Approval Mode:** Default to **Manual** (show `shotlist.json`, prompts, and `style_bible.md` before queuing GPU renders). Switch to **Automatic** only when the user explicitly asks for end-to-end unattended execution.
- **Bundled stdlib/ffmpeg scripts:**
  - `.agents/skills/audio-to-shotlist/scripts/analyze_audio.py` — Pause/beat shot list planner (`--fps 16|24`, `4n + 1`, `640×640` square).
  - `.agents/skills/sound-design-and-sfx/scripts/make_sfx.py` — License-free SFX WAV synthesizer + `sfx-manifest.json` peak offsets.
  - `.agents/skills/captions-and-rtl-subtitles/scripts/check_captions.py` — ASS/SRT CPS (ZWNJ/diacritic-aware), duration, gap, `MarginV/R/L`, and RTL bidi isolate validator.
  - `.agents/skills/final-render-mastering/scripts/qa_video.py` — `ffprobe`, `--expected-duration`, `blackdetect`, `freezedetect`, `silencedetect`, `ebur128`, and `4×3` contact sheet.
  - `.agents/skills/telegram-video-delivery/scripts/send_telegram_video.py` — Safe `curl --config -` / `--form-string` Bot API delivery (`50 MB` cloud / `2 GB` Local API).
