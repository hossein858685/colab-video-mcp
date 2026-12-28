---
name: colab-video-operator
description: Operate this repository's Google Colab T4 + ComfyUI + Wan 2.1 (1.3B) video generator via Cloudflare Tunnel and comfyui-mcp-server. Use when setting up a session, checking available models/nodes, avoiding OOM crashes, queuing clip generation jobs, or managing outputs in Google Drive.
---

# Colab Video Operator (`ComfyUI + Wan 2.1 1.3B + MCP`)

Runbook for operating the video generation stack in this repository reliably on a free Google Colab T4 (15 GB VRAM, ~12 GB system RAM).

## 1. Repository Stack

| Component | Exact Path / Identifier | Purpose |
| :--- | :--- | :--- |
| Colab Notebook | `run.ipynb` | Mounts Drive, clones repo, runs `setup.sh`, starts ComfyUI & Cloudflare Tunnel |
| Installer Script | `setup.sh` | Installs `aria2`, ComfyUI, custom nodes, Wan 2.1 models, `cloudflared` |
| Diffusion Model | `models/diffusion_models/wan2.1_t2v_1.3B_fp16.safetensors` | Lightweight Wan 2.1 **Text-to-Video** model (~2.8 GB FP16) |
| Text Encoder | `models/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors` | FP8 quantized UMT5-XXL (keeps 12 GB RAM safe) |
| VAE | `models/vae/wan_2.1_vae.safetensors` | Wan 2.1 video VAE |
| Custom Nodes | `ComfyUI-GGUF`, `ComfyUI-VideoHelperSuite` | GGUF model loading & MP4 video encoding |
| Output Folder | `/content/ComfyUI/output` → `/content/drive/MyDrive/Colab_Video_Outputs` | Persistent Google Drive symlink |
| Tunnel Binary | `/content/cloudflared` | Exposes `http://127.0.0.1:8188` as `*.trycloudflare.com` |
| MCP Server | `comfyui-mcp-server` (via `uvx`) | Reads `COMFYUI_URL` env var |

> **Important T2V vs I2V Check:** The default `setup.sh` pre-installs **`wan2.1_t2v_1.3B_fp16.safetensors`** (Text-to-Video). If a task requires true **Image-to-Video (I2V)** from a generated first frame, first inspect available models/nodes via MCP. If no I2V model is installed, either:
> 1. Download a compatible I2V model (e.g., a quantized GGUF Wan 2.1 I2V build that fits T4 VRAM/RAM) and an I2V workflow JSON into `workflows/`, **or**
> 2. Adapt the prompt using **Stage C (T2V Adaptation)** from `first-frame-and-i2v-prompts`.

## 2. Pre-Flight Checklist (Before Every Batch)

1. Confirm `COMFYUI_URL` points to the active `https://*.trycloudflare.com` URL printed by Cell 3 of `run.ipynb`.
2. Query ComfyUI via MCP to verify:
   - Server responds healthy.
   - Expected diffusion model, text encoder, and VAE are listed.
   - `VHS_VideoCombine` (from `ComfyUI-VideoHelperSuite`) is available for MP4 output.
3. Confirm target **aspect ratio**, **FPS (16 fps native for Wan 2.1)**, and **project folder naming** inside `Colab_Video_Outputs/<project_name>/`.
4. Always run **one short test clip** (e.g., 33 frames / ~2s) first to confirm VRAM stability and visual style before queuing a full sequence.

## 3. Colab T4 Safe Operating Limits

Stay inside these envelopes to avoid OOM crashes or Colab disconnects:

| Aspect Ratio | Recommended 480p Size | Native FPS | Max Safe Frames |
| :--- | :--- | :--- | :--- |
| Landscape (16:9) | `832 × 480` | `16` | `81` (~5.0s) |
| Vertical (9:16 Reels/Shorts) | `480 × 832` | `16` | `81` (~5.0s) |
| Square (1:1) | `624 × 624` | `16` | `81` (~5.0s) |

- Width and height **must be multiples of 16**.
- Frame count **must follow `4n + 1`**: `17` (1.0s), `33` (2.0s), `49` (3.0s), `65` (4.0s), `81` (5.0s).
- Keep ComfyUI running with `--lowvram` (already set in `run.ipynb`).
- **Queue clips one at a time** (or strictly sequential batch) and wait for completion + file save before submitting the next heavy clip.
- Recommended starting sampler settings for Wan 2.1 1.3B:
  - Steps: `25–30`
  - CFG: `5.0–6.5` (lower to `4.5–5.0` if motion distorts or over-saturates)
  - Shift / Flow: `5.0` (standard for 480p)

## 4. Clip Naming & Organization

Save every generated clip with deterministic, sortable filenames:

```text
Colab_Video_Outputs/<project_slug>/
├── style_bible.md
├── shotlist.json
├── frames/
│   ├── shot_01_first.png
│   └── shot_02_first.png
├── clips/
│   ├── shot_01_v1.mp4
│   ├── shot_02_v1.mp4
│   └── shot_02_v2.mp4   # re-roll if v1 fails QA
└── final/
    └── master_1080p.mp4
```

## 5. Speed & Quality Optimization Notes (T4)

- **Generate 480p, upscale in mastering:** Generating native `720p` on free Colab T4 is dramatically slower and OOM-prone. Always generate clean `480×832` / `832×480` clips and upscale + sharpen + add fine grain in `final-render-mastering`.
- **Optional acceleration (advanced workflows):** If upgrading from native ComfyUI nodes to wrapper nodes (e.g., Kijai WanVideoWrapper), enabling **TeaCache** (~20% faster) and **SageAttention** (~40–50% faster) can roughly halve render times—always test 1 short clip first to confirm no flickering artifacts on your scene.
- **Step sweet spot:** `20` steps is fast for draft/hook testing; `25–30` steps gives noticeably cleaner detail on final keepers.

## 6. Failure Recovery Playbook

- **Tunnel URL expired / 502 / Connection refused:** Colab session slept or Cell 3 restarted. Grab the new `trycloudflare.com` URL and update `COMFYUI_URL`.
- **CUDA Out of Memory (OOM):**
  1. Reduce frame count by one step (e.g., `81 → 65` or `65 → 49`).
  2. Confirm resolution is 480p class (`832×480` or `480×832`).
  3. Confirm no duplicate ComfyUI process is running and `--lowvram` is active.
- **Slow or stuck generation (> 5–8 min for 1 clip):** Check queue status via MCP; confirm GPU accelerator is actually set to **T4** (not CPU) in Colab Runtime settings.
- **Model not found:** Verify Cell 1 (`setup.sh`) finished cleanly and inspect `/content/ComfyUI/models/{diffusion_models,text_encoders,vae}`.

## 7. Recommended End-to-End Skill Order

1. `short-form-hook-director` → Lock 3-second hook, editorial beats, VO word budget, and 9:16 safe zones.
2. `reference-style-analyzer` → Build `style_bible.md` from reference video/images.
3. `audio-to-shotlist` → Analyze audio and lock exact per-shot durations & frame counts.
4. `first-frame-and-i2v-prompts` → Write Stage A (first frame) + Stage B (I2V motion) or Stage C (T2V).
5. `colab-video-operator` (this skill) → Run test clip, then generate clips sequentially.
6. `video-continuity-and-assembly` → QA every clip, re-roll weak shots, lock continuity.
7. `sound-design-and-sfx` → Layer ambience beds, whooshes, risers, impacts, and J/L-cuts.
8. `captions-and-rtl-subtitles` → Style and burn safe-zone captions (including Persian RTL shaping).
9. `final-render-mastering` → Normalize, stitch, color-match, mix audio to `-14 LUFS`, export 1080p MP4.
10. `telegram-video-delivery` → Deliver verified output via Telegram Bot API (`50 MB` cloud / `2 GB` Local API).
