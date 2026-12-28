---
name: first-frame-and-i2v-prompts
description: Write synchronized Stage A first-frame image prompts and Stage B Image-to-Video (I2V) motion prompts (plus Stage C T2V fallback for Wan 2.1 1.3B) from an audio shot list and Style Bible. Use when generating or improving prompts for video shots.
---

# First-Frame & I2V Prompt Writer

Write clean, controllable English prompts for every shot in `shotlist.json` using the locked `style_bible.md`. Keep **image composition** and **temporal motion** strictly separated so the video model moves naturally instead of warping geometry.

---

## Stage A — First-Frame Image Prompt (Static Only)

Describe **one frozen photograph**—zero motion verbs (`walking`, `zooming`, `flying` are forbidden here; use static posture/state instead, like `mid-stride`, `poised`, `billowing`).

### Formula (60–110 words)

```text
[Global Style Prefix from style_bible.md],
[Shot Size & Camera Angle],
[Subject + Locked Anchor Details + Static Pose & Expression],
[Foreground / Midground / Background Environment],
[Lighting Direction & Practical Sources],
[Lens Feel & Depth of Field],
[Atmospheric Texture & Composition Space]
```

### Checklist
- Reserve clean negative space if Persian/English subtitles will sit at the bottom third.
- Keep **one clear focal subject** per shot (1.3B models lose coherence with crowded multi-character scenes).
- Anchor left/right position and screen direction explicitly if the shot cuts directly to/from a related angle.

---

## Stage B — Image-to-Video (I2V) Motion Prompt (Motion Only)

The first frame **already defines** the subject, colors, outfit, and scenery. Do **not** re-describe the entire painting—wasting tokens on static appearance causes flicker and identity drift. Keep pure motion prompts tight at **`20–50` words** (minimal quality tags).

### Formula (Trajectory + Directional Lock)

```text
[Start Pose/State] → [Primary Motion Path (1 clear verb + speed)] → [End State],
[Secondary Environmental Motion (hair, fabric, dust, smoke, water, flames)],
[Single Camera Move (1 move only + speed)],
[Directional / Lighting Constraint if needed]
```

*Example directional lock:* `"Character remains facing right throughout; no full body rotation; maintain consistent warm light from upper left."`

### Examples

| Weak I2V Prompt (Avoid) | Strong I2V Prompt (Use) |
| :--- | :--- |
| "A cinematic epic dark man standing in ancient desert wearing red cloak with golden sunlight, he turns and runs and camera zooms fast and spins around him." | "Slow, steady push-in. He gently turns his head toward the horizon while remaining in profile. Wind ripples the heavy cloak and sweeps dust rightward. Warm side light stays consistent." |
| "Beautiful 4k woman smiling in coffee shop, cinematic lighting, steam, realistic skin, ultra detailed." | "Locked tripod shot. She slowly raises the warm ceramic cup, pauses with a calm half-smile, and blinks naturally. Delicate wisps of steam curl upward through the sunlit window rays." |

---

## Stage C — T2V Adaptation (For Default `wan2.1_t2v_1.3B_fp16`)

This repository's default `setup.sh` profile (`MODEL_PROFILE=wan21_1.3b`) installs **`wan2.1_t2v_1.3B_fp16.safetensors`** (Text-to-Video, `16 fps`). If you want true Stage B **Image-to-Video**, run `setup.sh` with **`MODEL_PROFILE=wan22_ti2v_5b_gguf`** (or `both`) and use `workflows/wan22_ti2v_5b_gguf_i2v_api.json` (native **`24 fps`**, match `start_image` aspect ratio to target dimensions because `Wan22ImageToVideoLatent` center-crops mismatches). When no I2V model is active, merge Stage A + Stage B into a single tight prompt (`80–120` words optimal for Wan 2.1—too short lets the model hallucinate random details):

```text
[Global Style Prefix], [Shot Size + Angle], [Subject + Anchor Details]
[1 Primary Action] in [Environment + Lighting + Atmosphere].
[Secondary Motion]. [1 Single Slow Camera Move].
```

### Proven Wan 2.1 Camera Control Phrasing
Wan 2.1 responds much more reliably to plain physical camera descriptions than buzzwords:
- **Tracking / Follow:** `"camera follows smoothly behind..."`, `"moves alongside the subject at walking pace"`
- **Push-in / Pull-back:** `"slow, steady dolly-in toward..."`, `"gentle backward pull revealing..."`
- **Pan / Tilt:** `"slow horizontal pan from left to right across..."`, `"locked tripod tilting gently upward to..."`
- **Static Stability:** `"locked tripod shot, stable horizon"` (best for delicate faces, hands, and text-free close-ups)

### LoRA Usage Rules (When Added)
- Always lock the base prompt **without LoRAs** first so you can isolate what changes.
- Test on a single short clip at moderate strength **`0.6–0.8`**; avoid stacking more than `1 style + 1 character` LoRA on 1.3B models.

Keep it concrete, nouns first, and **never stack competing camera moves** (e.g., never combine `pan left` + `orbit` + `dolly zoom` in one 1.3B clip).

---

## Baseline Negative Prompt

Start from the locked negative prompt in `style_bible.md` and adjust only if a specific defect appears:

```text
blurry, low quality, distorted anatomy, deformed hands, extra fingers, warped face, morphing objects, flicker, jittery camera, rapid zoom, text, watermark, subtitles, logo, oversaturated, plastic skin, duplicate subject
```

## Troubleshooting Common Wan 2.1 Defects

| Defect Seen in Test Clip | Root Cause | Exact Prompt / Setting Fix |
| :--- | :--- | :--- |
| Face or hands melt mid-clip | Too much motion or tight crop with fast action | Reduce camera speed to `static tripod` or `very slow push-in`; lower CFG slightly (`4.5–5.0`); use wider framing |
| Scene completely morphs halfway | Prompt has 2–3 competing actions or scene changes | Keep **1 primary action + 1 camera move** per clip; split big beats into 2 separate shots |
| Flickering brightness / neon tint | Over-stacked quality buzzwords (`HDR, 8k, masterpiece, ultra...`) | Remove buzzwords; describe real lighting (`soft tungsten key light, deep matte shadows`) |
| Frozen / almost no movement | Prompt reads purely static | Add a concrete visible verb + secondary motion (`wind sweeps dust`, `smoke curls upward`) |
| Weird gibberish text appears | Prompt mentions signs, banners, books, or screens | Remove text-bearing nouns or explicitly add `blank unlettered surface` + `text, letters` in negative |

## Sources
- **Official:** ComfyUI Wan 2.1 / 2.2 workflow specs (`docs.comfy.org`, `832×480` / `480×832`, `4n+1` frames, `shift=8.0`).
- **Empirical:** Motion trajectory & directional locks (`zysilm-ai/ai-video-producer-skill`), concise 20–50 word I2V prompt guidance (`MCKRUZ/ComfyUI-Expert`), source-separation convention (`artokun/comfyui-mcp`).
