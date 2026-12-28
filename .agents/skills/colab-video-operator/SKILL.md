---
name: colab-video-operator
description: Operate this repository's Google Colab T4 + ComfyUI + Wan 2.1/2.2 video generator via Cloudflare Tunnel and MCP. Use when setting up a session, picking Wan 2.1 vs Wan 2.2 GGUF profiles, tuning Turing T4 VRAM/RAM flags, queuing clips, or debugging failures.
---

# Colab Video Operator (`ComfyUI + Wan 2.1 / 2.2 + MCP`)

Runbook for operating this repository reliably on a free Google Colab **Tesla T4** (Turing `sm_75`, 15–16 GB VRAM, ~12–13 GB system RAM).

## 1. Repository Stack & Model Profiles

`setup.sh` supports configurable profiles via Colab form fields in `run.ipynb` (or environment variables):

| Component | Default (`wan21_1.3b`) | Optional (`wan22_ti2v_5b_gguf` / `both`) |
| :--- | :--- | :--- |
| Diffusion Model | `models/diffusion_models/wan2.1_t2v_1.3B_fp16.safetensors` (~2.8 GB, T2V only) | `models/unet/Wan2.2-TI2V-5B-Q4_K_M.gguf` (**3.43 GB**, or `Q6_K` 4.21 GB — hybrid **T2V + I2V**) |
| Text Encoder | `models/text_encoders/umt5-xxl-encoder-Q5_K_M.gguf` (via `CLIPLoaderGGUF`, `type=wan`) | Same (`TEXT_ENCODER=gguf_q5` default, or `gguf_q4` 3.66 GB, or legacy `fp8` 6.74 GB) |
| VAE | `models/vae/wan_2.1_vae.safetensors` (**16-ch**) | `models/vae/wan2.2_vae.safetensors` (**48-ch, TI2V-5B only**) |
| Workflow JSON | `workflows/wan21_t2v_1.3b_gguf_api.json` | `workflows/wan22_ti2v_5b_gguf_{t2v,i2v}_api.json` |
| Custom Nodes | `ComfyUI-GGUF`, `ComfyUI-VideoHelperSuite` | Same |
| System Tools | `aria2`, `ffmpeg`, `unzip`, `fontconfig`, `Vazirmatn` v33.003 TTF | Same |
| Output Folder | `/content/ComfyUI/output` → `/content/drive/MyDrive/Colab_Video_Outputs` | Same |

> **Critical VAE Rule:** Never mix `wan_2.1_vae.safetensors` (16-ch) with `Wan2.2-TI2V-5B` (48-ch). Also check `TEXT_ENCODER`: if switching to `fp8`, swap node `2` from `CLIPLoaderGGUF` to `CLIPLoader`.

## 2. Tesla T4 (`sm_75`, Turing) Hardware Rules

- **Native precision:** T4 accelerates **FP16** and **INT8** natively on Tensor Cores. It has **no native BF16 or FP8** hardware acceleration (those emulate or upcast).
- **Text encoder RAM win:** Keep `TEXT_ENCODER=gguf_q5` (or `gguf_q4`) as default instead of `umt5_xxl_fp8` (6.74 GB) to avoid system RAM pressure on Colab's ~12 GB RAM.
- **DynamicVRAM flag (important):** In newer ComfyUI builds, **`--lowvram` is inert when DynamicVRAM is active** (default). `run.ipynb` uses `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` and `--vram-headroom 1.0`. Only enable `FORCE_LEGACY_LOWVRAM=True` (`--disable-dynamic-vram --lowvram`) if you hit persistent allocation issues.
- **SageAttention warning on T4:** Standard **SageAttention 2/3** targets Ampere+ (`sm_80+`) and can fail on T4 with `ptxas: Feature '.bf16' requires .target sm_80 or higher`. On T4, stick to PyTorch SDPA by default; only use SageAttention if specifically installing **SageAttention 1** (with Triton 3.1/3.2) or a custom `sm_75` wheel.
- **Step caching:** Prefer ComfyUI's **built-in `EasyCache` node** (between `ModelSamplingSD3` and `KSampler`) over deprecated third-party TeaCache nodes—benchmark 1 clip first since speedups vary.
- **Distillation LoRAs & Turbo checkpoint caveat:**
  - For **Wan 2.1 1.3B**, **CausVid LoRA v2** (`Kijai/WanVideo_comfy`, attention-only without block 0) reduces steps from ~30–50 down to **8 steps**.
  - For **Wan 2.2 + LightX2V 4-step LoRA**, note that if a run is **memory-bound at the VRAM ceiling**, adding LoRA residency can occasionally make renders *slower*, not faster. Always benchmark on T4.
  - Optional fast variant: **`hum-ma/Wan2.2-TI2V-5B-Turbo-GGUF`** (4-step Turbo, `CFG 1`, `Q4_K_M` ~3.44 GB) can speed up draft iterations on T4; treat it as an optional manual swap and benchmark one clip first.

## 3. MCP Connection & Security

Two primary MCP servers work with the `trycloudflare.com` URL printed by Cell 3 of `run.ipynb`:

- **`artokun/comfyui-mcp` (Node/npm, feature-rich):** `npx -y comfyui-mcp@latest --comfyui-url <URL>` (add `--compact` if tool search is disabled to save context tokens).
- **`Comfy-Org/comfy-mcp` (Official, wraps `comfy-cli>=1.14.0`):** Set **both** `COMFYUI_URL=<URL>` *and* `COMFY_LOCAL_URL=<URL>` (`COMFYUI_URL` alone leaves introspection tools like `/object_info` pointing at `127.0.0.1:8188`).
- **Multi-target hardware check:** Some MCP `server_info` tools report the *MCP host* machine rather than Colab's T4. Always confirm active GPU/VRAM via target **`GET $COMFYUI_URL/system_stats`**, keep **one in-flight job at a time**, and record seed/settings/outcome in `Colab_Video_Outputs/<project_slug>/run-log.md`.

> **Security:** Quick `trycloudflare.com` tunnels have **no authentication** and no SLA (Cell 3 auto-restarts `cloudflared` without killing ComfyUI if a blip occurs). Keep the URL private, keep ComfyUI bound strictly to `127.0.0.1`, and **never** pass API keys or bot tokens in ComfyUI launch arguments (MCP servers return `/system_stats` launch args directly to the LLM).

## 4. Safe Generation Envelopes (`4n + 1`, Multiple of `32`)

| Aspect Ratio | Safe 480p Size | Wan 2.1 Native FPS / Max | Wan 2.2 TI2V-5B Native FPS / Max |
| :--- | :--- | :---: | :---: |
| Landscape (16:9) | `832 × 480` | `16 fps` / `81` (~5.06s) | `24 fps` / `121` (~5.04s) |
| Vertical (9:16 Reels/Shorts) | `480 × 832` | `16 fps` / `81` (~5.06s) | `24 fps` / `121` (~5.04s) |
| Square (1:1) | **`640 × 640`** | `16 fps` / `81` (~5.06s) | `24 fps` / `121` (~5.04s) |

> **Mod-32 Rule:** `Wan22ImageToVideoLatent` enforces `step: 32` (`624×624` is invalid — always use `640×640`). It also scales and **center-crops** `start_image` if its aspect ratio differs from target dimensions.

- Always run **one short test clip** (`33` frames @ `16 fps` or `49` frames @ `24 fps`, ~2s, `20` steps) before queuing a batch.
- Recommended sampler defaults: `ModelSamplingSD3(shift=8.0)`, `uni_pc` / `simple`, `20–30` steps (`25` for Wan 2.1, `20` for Wan 2.2 TI2V-5B), CFG `5.0–6.0`.
- Queue clips **sequentially**—never submit parallel video jobs on a single T4.
- Drive caching note: setting `CACHE_MODELS_DRIVE=1` saves model weights to `MyDrive/Colab_Model_Cache` and copies them atomically once to local SSD `/content/ComfyUI/models` at session start (never stream weights directly off Drive during sampling).

## 5. Clip Naming & Organization

```text
Colab_Video_Outputs/<project_slug>/
├── style_bible.md
├── shotlist.json
├── run-log.md           # seed, profile, steps, timings, pass/fail notes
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

## 6. Failure Recovery & Structured Error Playbook

Classify failures into 4 buckets (**Server**, **Workflow**, **Performance**, **Quality**) and handle deterministically:

- **`SERVER_UNAVAILABLE` / 502 / Connection refused:** Fail fast (do not guess ports or scan disks). If Cell 3 auto-restarted `cloudflared`, copy the **new** `trycloudflare.com` URL into `COMFYUI_URL` + `COMFY_LOCAL_URL`. Note: some corporate DNS or ad-blockers (e.g., OpenDNS/EasyList) filter `trycloudflare.com`—test from a neutral DNS if the tunnel looks unreachable while `cloudflared.log` shows active registration. Inspect `/content/comfyui.log` and `/content/cloudflared.log`.
- **`WORKFLOW_NOT_API_FORMAT`:** ComfyUI UI exports (`{nodes, links}`) cannot be POSTed to `/prompt`. Use the API-format templates in `workflows/` (or ComfyUI *Save (API)* with Dev mode enabled).
- **`NODE_NOT_FOUND` / `MODEL_MISSING`:** Check `/object_info` via MCP; verify `workflows/README.md` pairing (`wan_2.1_vae` vs `wan2.2_vae`) and confirm `MODEL_PROFILE` matches the workflow JSON.
- **`Expected scalar type BFloat16 but found Float` (Turing T4):** Precision mismatch because T4 lacks native BF16. Ensure FP16/GGUF weights are paired properly or test launching with `--force-fp16`.
- **Stuck / hung queue (HTTP API recovery):**
  - Check queue: `GET $COMFYUI_URL/queue`
  - Cancel active job: `POST $COMFYUI_URL/interrupt`
  - Unload models & clear VRAM: `POST $COMFYUI_URL/free` with JSON `{"unload_models": true, "free_memory": true}`
  - Inspect job verdict: `GET $COMFYUI_URL/history/<prompt_id>`
- **CUDA Out of Memory (OOM):**
  1. Reduce frame count one step (`81 → 65` @ 16fps or `121 → 97 → 73` @ 24fps).
  2. Increase `--vram-headroom` (e.g., `1.5–2.0`) or toggle `FORCE_LEGACY_LOWVRAM=True`.
  3. Switch `TEXT_ENCODER=gguf_q4` if system RAM spikes.

*(Error taxonomy & HTTP recovery patterns inspired by `MCKRUZ/ComfyUI-Expert`, `MieMieeeee/comfyui-agent-skill`, and multi-target safety checks from `BuffMcBigHuge/Comfiest`.)*

## 7. Recommended End-to-End Skill Order

1. `short-form-hook-director` → Lock 3-second hook, editorial beats, VO word budget, and 9:16 safe zones.
2. `reference-style-analyzer` → Build `style_bible.md` from reference video/images.
3. `audio-to-shotlist` → Analyze audio and lock exact per-shot durations & frame counts.
4. `first-frame-and-i2v-prompts` → Write Stage A (first frame) + Stage B (I2V motion) or Stage C (T2V).
5. `colab-video-operator` (this skill) → Run test clip, then generate clips sequentially.
6. `video-continuity-and-assembly` → QA every clip, re-roll weak shots, lock continuity.
7. `sound-design-and-sfx` → Layer ambience beds, whooshes, risers, impacts, and J/L-cuts.
8. `captions-and-rtl-subtitles` → Style and burn safe-zone captions (including Persian RTL shaping).
9. `final-render-mastering` → Normalize, stitch, color-match, **two-pass** `-14 LUFS` audio master, export 1080p MP4.
10. `telegram-video-delivery` → Deliver verified output via Telegram Bot API (`50 MB` cloud / `2 GB` Local API).
