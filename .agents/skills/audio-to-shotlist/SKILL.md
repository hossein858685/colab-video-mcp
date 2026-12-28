---
name: audio-to-shotlist
description: Analyze voiceover or music audio tracks to determine exact shot durations, pacing, and Wan 2.1/2.2 frame counts (4n+1 at 16fps or 24fps). Use whenever planning how many seconds each video clip should be based on audio, narration pauses, or music beats.
---

# Audio-to-Shotlist (Duration & Pacing Planner)

Turn an audio track (voiceover, music, or mixed VO + BGM) into a precise, beat-aligned `shotlist.json` tailored for **Wan 2.1 (`16 fps`, max `81`)** or **Wan 2.2 TI2V-5B (`24 fps`, max `121`)** — always **`4n + 1` frames per clip**.

## 1. Quick Automated Analysis

Run the bundled helper script to get total duration, speech/pause segments, and recommended Wan frame counts:

```bash
# Default: Wan 2.1 (16 fps, max 81 frames)
python3 .agents/skills/audio-to-shotlist/scripts/analyze_audio.py path/to/audio.mp3 \
  --mode auto --fps 16 --highpass 80 --noise-db -32 --min-silence 0.25 \
  --output shotlist_draft.json

# Wan 2.2 TI2V-5B (native 24 fps, max 121 frames)
python3 .agents/skills/audio-to-shotlist/scripts/analyze_audio.py path/to/audio.mp3 \
  --mode auto --fps 24 --highpass 80 --output shotlist_draft.json
```

Requirements: `ffmpeg` and `ffprobe` on `PATH` (standard on Linux/Colab).

- `--mode auto` (default) uses speech pause detection (`silencedetect` with `80 Hz` rumble cleanup) and automatically falls back to even beat pacing (`--beat-sec 2.5`) if no pauses exist on tracks longer than 6s (e.g., pure music).
- `--fps 24` automatically sets `max_frames=121` (`~5.04s`). Override with `--max-frames` if needed (must be `4n + 1`).
- Use `--mode music --beat-sec 2.0` to force fast rhythmic cuts for BGM-driven montages.
- The output JSON includes `sum_target_sec`, `duration_delta_sec`, `native_fps`, and `max_frames` (plus `pad_clamped: true` if a shot hit the cap and lost transition pad).

## 2. How Many Seconds Should Each Clip Be?

Never generate arbitrary clip lengths. Match every clip to the audio function:

| Audio / Narrative Role | Target Screen Duration | Why |
| :--- | :--- | :--- |
| **Hook (0–3s)** | `1.5s – 2.5s` (1–2 fast cuts) | Captures attention immediately before scroll-away |
| **Fast Action / Montage Beat** | `1.0s – 2.0s` | Syncs tightly to drum hits or rapid list items |
| **Standard Narration Line** | `2.5s – 4.0s` | Ideal comprehension + keeps T4 generation fast |
| **Emotional / Dramatic Reveal** | `3.5s – 5.0s` | Gives camera push-in time to land on the line |
| **Establishing Shot / Outro CTA** | `4.0s – 5.0s` | Lets viewers absorb scene or read CTA text |

### Rule for Long Narration Sentences (> 5.0s)

On a free Colab T4, Wan tops out cleanly at **~5.0s** (`81` frames @ `16 fps` for Wan 2.1, or `121` frames @ `24 fps` for Wan 2.2 TI2V-5B). Never stretch a single clip to 8–10 seconds. Instead:

- **6s – 7s sentence:** Split into **2 shots** of `~3.0s – 3.5s` (e.g., wide establishing → close-up detail on the key noun).
- **8s – 10s sentence:** Split into **2–3 shots** matching clause pauses (comma / breath / emphasis word).
- **Short punchy phrase (< 1.5s):** Generate `17`/`25` frames (`16 fps`) or `25`/`37` frames (`24 fps`) and trim cleanly to the exact transient in final assembly, **or** hold a dramatic beat from the previous shot.

## 3. Exact Duration → Wan Frame Count Table (`4n + 1`)

Wan requires frame counts strictly equal to **`4n + 1`**:

| Frames | @ `16 fps` (Wan 2.1) | @ `24 fps` (Wan 2.2 TI2V-5B) | Best Use |
| :---: | :---: | :---: | :--- |
| `17` | `1.06s` | `0.71s` | Hard-hit montage insert / flash cut |
| `25` | `1.56s` | `1.04s` | Fast hook cut / accent beat |
| `33` | `2.06s` | `1.38s` | Quick action / B-roll beat |
| `41` | `2.56s` | `1.71s` | Brisk narration line |
| `49` | `3.06s` | `2.04s` | Standard storytelling (2s @ 24fps, 3s @ 16fps) |
| `57` | `3.56s` | `2.38s` | Balanced scene with slow camera move |
| `65` | `4.06s` | `2.71s` | Dramatic reveal / breathing room |
| `73` | `4.56s` | `3.04s` | Slow establishing shot (3s @ 24fps) |
| `81` | **`5.06s` (max Wan 2.1)** | `3.38s` | Max Wan 2.1 @ 16fps |
| `97` | — | `4.04s` | 4s beat @ 24fps (Wan 2.2 TI2V-5B) |
| `121` | — | **`5.04s` (max Wan 2.2)** | Max Wan 2.2 TI2V-5B @ 24fps |

> **Golden Padding Rule:** Always generate **+4 to +8 extra frames** (~0.25s–0.5s buffer) beyond the exact target slot if you plan to use **crossfades (`xfade`)** in `final-render-mastering`. Hard cuts only need exact slot rounding up to the nearest `4n+1`.

## 4. `shotlist.json` Schema

Keep every project's shot list in this exact format so downstream skills (`first-frame-and-i2v-prompts`, `colab-video-operator`, `final-render-mastering`) stay perfectly aligned:

```json
{
  "project": "sample_reel",
  "audio_file": "voiceover.mp3",
  "total_audio_sec": 18.4,
  "aspect_ratio": "9:16",
  "resolution": [480, 832],
  "native_fps": 16,
  "shots": [
    {
      "id": "shot_01",
      "start_sec": 0.0,
      "end_sec": 2.4,
      "target_sec": 2.4,
      "wan_frames": 41,
      "generated_sec": 2.56,
      "transition_out": "cut",
      "audio_cue": "Opening hook phrase or drum drop",
      "visual_intent": "Wide silhouette revealed through drifting fog",
      "energy": "high",
      "first_frame_prompt": "",
      "motion_prompt": ""
    }
  ]
}
```

## 5. Quality Check Before Moving to Prompting

- Sum of all `target_sec` equals `total_audio_sec` (within `±0.05s`).
- No shot exceeds `5.0s` (`81` frames).
- Every `wan_frames` value satisfies `(wan_frames - 1) % 4 == 0`.
- First shot lands visually strong within `0.0s – 2.5s` (no slow black fade-in unless the audio explicitly builds up).
- Consecutive shots alternate framing distance (wide → medium → close-up) to avoid monotonous cuts.
