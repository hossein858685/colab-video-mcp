# Ready-to-Use ComfyUI Workflow Templates (API Format)

All `*.json` files in this folder are copied automatically into `/content/ComfyUI/user/default/workflows/` by `setup.sh`, and can be submitted directly via MCP (`POST /prompt` API format).

| Workflow File | Required `MODEL_PROFILE` | Mode | Native FPS | Model + VAE Pairing |
| :--- | :--- | :--- | :---: | :--- |
| `wan21_t2v_1.3b_gguf_api.json` | `wan21_1.3b` *(default)* | Text-to-Video | `16` | `wan2.1_t2v_1.3B_fp16.safetensors` + **`wan_2.1_vae.safetensors`** (16-ch) |
| `wan22_ti2v_5b_gguf_t2v_api.json` | `wan22_ti2v_5b_gguf` or `both` | Text-to-Video | `24` | `Wan2.2-TI2V-5B-Q4_K_M.gguf` + **`wan2.2_vae.safetensors`** (48-ch) |
| `wan22_ti2v_5b_gguf_i2v_api.json` | `wan22_ti2v_5b_gguf` or `both` | **Image-to-Video** | `24` | `Wan2.2-TI2V-5B-Q4_K_M.gguf` + **`wan2.2_vae.safetensors`** (48-ch) |

> **Important VAE Rule:** Never mix `wan_2.1_vae.safetensors` (16-ch, 8× spatial) with `Wan2.2-TI2V-5B` (48-ch, 16× spatial). Always keep the pairings above intact.

## Switching Text Encoder or Quant

- All templates default to `CLIPLoaderGGUF` with `umt5-xxl-encoder-Q5_K_M.gguf` (`TEXT_ENCODER=gguf_q5`).
- If you set `TEXT_ENCODER=gguf_q4`, update `clip_name` in node `2` to `umt5-xxl-encoder-Q4_K_M.gguf`.
- If you set `TEXT_ENCODER=fp8`, change node `2` `class_type` to `CLIPLoader` and `clip_name` to `umt5_xxl_fp8_e4m3fn_scaled.safetensors`.
- If you set `WAN22_QUANT=Q6_K`, update `unet_name` in node `1` to `Wan2.2-TI2V-5B-Q6_K.gguf`.

## Common Editable Slots

- **Node `5` (`CLIPTextEncode`):** Positive prompt (or I2V motion prompt).
- **Node `6` (`CLIPTextEncode`):** Negative prompt.
- **Node `7` (`EmptyHunyuanLatentVideo` / `Wan22ImageToVideoLatent`) or `8` (in I2V):**
  - `width`, `height`: **multiples of 32** for `Wan22ImageToVideoLatent` (`480×832`, `832×480`, `640×640` — note `624×624` is invalid!). `Wan22ImageToVideoLatent` scales and **center-crops** `start_image` if its aspect ratio differs from target dimensions.
  - `length` (`4n + 1`): max `81` (~`5.06s` @ `16 fps`) for Wan 2.1, or up to `121` (~`5.04s` @ `24 fps`) for Wan 2.2 TI2V-5B.
- **Node `8` / `9` (`KSampler`):** `seed`, `steps`, `cfg`.
- **Node `10` / `11` (`VHS_VideoCombine`):** `filename_prefix` (e.g., `my_project/clips/shot_01_v1`) and `frame_rate` (`16` for Wan 2.1, `24` for Wan 2.2 TI2V-5B).
- **Optional speedup:** Insert ComfyUI's built-in `EasyCache` node between `ModelSamplingSD3` (`4`) and `KSampler` when testing faster renders.
