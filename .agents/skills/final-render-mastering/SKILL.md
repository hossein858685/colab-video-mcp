---
name: final-render-mastering
description: Normalize, stitch, color-match, sync to audio, loudness-master (-14 LUFS), and export the final video using ffmpeg. Use as the final stage after all individual clips pass QA in video-continuity-and-assembly.
---

# Final Render & Mastering (`ffmpeg`)

Combine individually generated 480p clips (`16 fps` Wan 2.1 or `24 fps` Wan 2.2 TI2V-5B) with the master audio track into a single cohesive, broadcast-ready **1080p MP4**.

## 1. Normalize Every Clip First (Prevent Concat Failures)

Never blindly concat raw AI clips—minor mismatches in timebase, pixel format, or SAR cause frozen frames or audio drift. Normalize each passing clip to identical specs (`30 fps`, `yuv420p`, exact target resolution, exact trimmed slot duration):

Example for **9:16 Vertical (1080×1920)** (for **16:9**, swap to `1920:1080`):

```bash
mkdir -p normalized

# Example: trim shot_01 to exact 2.40s slot and upscale cleanly with Lanczos
ffmpeg -hide_banner -y -i clips/shot_01_v1.mp4 \
  -t 2.40 \
  -vf "fps=30,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,setsar=1" \
  -an -c:v libx264 -crf 16 -preset medium -pix_fmt yuv420p \
  normalized/shot_01.mp4
```

- Trim any shaky first/last frames using `-ss <offset>` before `-t <duration>` when needed.
- **Better frame interpolation (`16/24 → 30 fps`):** Avoid slow CPU-bound `ffmpeg minterpolate` on long batches. Prefer **RIFE** (`ComfyUI-Frame-Interpolation` or `REAL-Video-Enhancer` with RIFE 4.x) for cleaner, faster optical flow.
- **Optional AI upscaling:** For hero shots where Lanczos + subtle `unsharp` feels soft, run **SeedVR2 (3B INT8 ~3.4 GB)** or **Real-CUGAN / Real-ESRGAN** per shot before stitching.

## 2. Stitch Clips Together

### Option A — Clean Hard Cuts (Fastest & Default)

Create `concat_list.txt`:

```text
file 'normalized/shot_01.mp4'
file 'normalized/shot_02.mp4'
file 'normalized/shot_03.mp4'
```

Concat losslessly (or move directly into the unified grading pass below):

```bash
ffmpeg -hide_banner -y -f concat -safe 0 -i concat_list.txt \
  -c:v copy normalized/stitched_raw.mp4
```

### Option B — Timed Crossfades (`xfade`)

For a `0.30s` crossfade between two clips where clip 1 is `2.70s` (including its `0.30s` tail pad), set `offset = 2.70 - 0.30 = 2.40`:

```bash
ffmpeg -hide_banner -y \
  -i normalized/shot_01.mp4 -i normalized/shot_02.mp4 \
  -filter_complex "[0:v][1:v]xfade=transition=fade:duration=0.30:offset=2.40,format=yuv420p[v]" \
  -map "[v]" -c:v libx264 -crf 16 -preset medium normalized/stitched_raw.mp4
```

Chain additional inputs identically: `offset_k = sum(previous_clip_durations) - k * fade_duration`.

## 3. Unified Look & Cohesion Pass (Crucial!)

A light unified finishing pass glues separate AI generations into **one camera / one film stock**:

- Slight contrast & saturation unification (`eq`)
- Very subtle fine film grain (`noise=alls=4:allf=t+u`) — masks mild upscale softness and hides tiny AI compression differences
- Gentle unsharp mask (`unsharp=5:5:0.45:5:5:0.0`) after Lanczos upscale
- Optional subtle vignette (`vignette=PI/6`) for dark-cinematic styles

```bash
ffmpeg -hide_banner -y -i normalized/stitched_raw.mp4 \
  -vf "eq=contrast=1.04:saturation=0.96,unsharp=5:5:0.45:5:5:0.0,noise=alls=4:allf=t+u,vignette=PI/6" \
  -c:v libx264 -crf 16 -preset medium -pix_fmt yuv420p \
  normalized/graded_master.mp4
```

## 4. Audio Mastering — Two-Pass `loudnorm` (`-14 LUFS`)

> **Why Two-Pass?** Single-pass `loudnorm` operates dynamically and causes audible **volume pumping** on narration/VOD. Two-pass measures the whole track first, then applies `linear=true` constant gain (keeping natural dynamics) — **always pin `-ar 48000`**, because `loudnorm` internally resamples to `192 kHz`.

### Optional Step 4a — Mix Voiceover + Background Music (Auto-Ducking)

If combining VO + BGM (or feeding `normalized/premix_audio.wav` from `sound-design-and-sfx`), export an uncompressed premix WAV first:

```bash
ffmpeg -hide_banner -y -i audio/voiceover.mp3 -i audio/bgm.mp3 \
  -filter_complex "\
    [1:a]volume=0.22[bgm];\
    [bgm][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[ducked];\
    [0:a][ducked]amix=inputs=2:duration=first:normalize=0,\
    afade=t=in:st=0:d=0.10,alimiter=limit=0.95[out]" \
  -map "[out]" -ar 48000 -ac 2 \
  normalized/premix_audio.wav
```

### Step 4b — Pass 1: Measure Loudness JSON

```bash
ffmpeg -hide_banner -i normalized/premix_audio.wav \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json" \
  -f null -
```

Copy `input_i`, `input_tp`, `input_lra`, `input_thresh`, and `target_offset` from the printed JSON block.

### Step 4c — Pass 2: Apply Linear Normalization (`-ar 48000`)

```bash
ffmpeg -hide_banner -y -i normalized/premix_audio.wav \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=<input_i>:measured_TP=<input_tp>:measured_LRA=<input_lra>:measured_thresh=<input_thresh>:offset=<target_offset>:linear=true" \
  -ar 48000 -ac 2 -c:a aac -b:a 192k \
  normalized/audio_master.m4a
```

*(Note: if `linear=true` would push true peak over `-1.5 dBTP`, `ffmpeg` automatically falls back to dynamic mode—run a gentle `alimiter` in premix first if needed. Targeting `-1.5 dBTP` leaves `0.5 dB` headroom for AAC encoding spikes before the `-1.0 dBTP` QA gate.)*

## 5. Final Mux & Platform Export

Lock final video cleanly to the mastered audio with explicit **BT.709** color tags (prevents playback color shift on Instagram Reels, Telegram, and QuickTime) and fast-start streaming metadata:

```bash
ffmpeg -hide_banner -y \
  -i normalized/graded_master.mp4 \
  -i normalized/audio_master.m4a \
  -map 0:v:0 -map 1:a:0 \
  -c:v libx264 -profile:v high -level 4.1 -crf 18 -preset slow -pix_fmt yuv420p \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -c:a copy \
  -shortest -movflags +faststart \
  final/master_1080p.mp4
```

| Platform Preset | Resolution | FPS | Loudness | Bitrate / CRF |
| :--- | :---: | :---: | :---: | :--- |
| Instagram Reels / Shorts / TikTok | `1080×1920` (9:16) | `30` | `-14 LUFS`, `-1.5 dBTP` | H.264 High, CRF 18, BT.709 |
| YouTube Landscape | `1920×1080` (16:9) | `30` | `-14 LUFS`, `-1.5 dBTP` | H.264 High, CRF 18, BT.709 |

## 6. Final Verification Gate (`qa_video.py`)

Run the bundled automated QA script before delivering `final/master_1080p.mp4`:

```bash
python3 .agents/skills/final-render-mastering/scripts/qa_video.py \
  final/master_1080p.mp4 \
  --target-lufs -14 \
  --max-tp -1.0 \
  --expected-duration <total_audio_sec_from_shotlist> \
  --contact-sheet final/qa_contact_sheet.jpg
```

It verifies:
- Video stream presence, `yuv420p` compatibility, exact duration vs `--expected-duration` (`±0.25s` default, catches accidental `-shortest` truncation), and audio `48000 Hz`.
- Zero unintended **black spans** (`blackdetect`), **frozen frames** (`freezedetect`), or **dead silence** ≥ 1.0s (`silencedetect`), failing immediately if `ffmpeg` exits non-zero.
- Integrated loudness within **`-14 ± 0.5 LUFS`** and true peak **`≤ -1.0 dBTP`** (with `0.05 dB` encoder slack).
- Exports a single **`4×3` (12-moment) contact sheet** (`final/qa_contact_sheet.jpg`) to spot bad cuts, aspect distortion, or caption clipping in one glance.

*(Optional companion: for one-shot ad-hoc editing/inspection outside this pipeline, `kajisho5/ffmpeg-skill` provides `check --content`, `look --strip`, and `prove`.)*

## 7. Next Step — Deliver via Telegram Bot

Once `qa_video.py` exits `0` and `final/qa_contact_sheet.jpg` looks clean, send `final/master_1080p.mp4` using `telegram-video-delivery` (handles `ffprobe` metadata, stdin token hiding, streaming preview, and both 50 MB cloud and **2 GB Local Bot API Server** modes).
