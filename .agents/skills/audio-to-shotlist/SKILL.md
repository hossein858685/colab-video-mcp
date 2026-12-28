---
name: audio-to-shotlist
description: Analyze voiceover or music audio tracks to determine exact shot durations, pacing, and Wan 2.1 frame counts (4n+1 at 16fps). Use whenever planning how many seconds each video clip should be based on audio, narration pauses, or music beats.
---

# Audio-to-Shotlist (Duration & Pacing Planner)

Turn an audio track (voiceover, music, or mixed VO + BGM) into a precise, beat-aligned `shotlist.json` tailored for **Wan 2.1 (16 fps, `4n + 1` frames per clip)**.

## 1. Quick Automated Analysis

Run the bundled helper script to get total duration, speech/pause segments, and recommended Wan 2.1 frame counts:

```bash
python3 .agents/skills/audio-to-shotlist/scripts/analyze_audio.py path/to/audio.mp3 \
  --mode auto \
  --highpass 80 \
  --noise-db -32 \
  --min-silence 0.25 \
  --output shotlist_draft.json
```

Requirements: `ffmpeg` and `ffprobe` on `PATH` (standard on Linux/Colab).

- `--mode auto` (default) uses speech pause detection (`silencedetect` with `80 Hz` rumble cleanup) and automatically falls back to even beat pacing (`--beat-sec 2.5`) if no pauses exist on tracks longer than 6s (e.g., pure music).
- Use `--mode music --beat-sec 2.0` to force fast rhythmic cuts for BGM-driven montages.
- The output JSON includes `sum_target_sec` and `duration_delta_sec` so you can verify exact alignment with `total_audio_sec`.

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

Wan 2.1 on a free Colab T4 tops out cleanly at **81 frames (~5.0s)**. Never try to stretch a single 1.3B clip to 8–10 seconds. Instead:

- **6s – 7s sentence:** Split into **2 shots** of `~3.0s – 3.5s` (e.g., wide establishing → close-up detail on the key noun).
- **8s – 10s sentence:** Split into **2–3 shots** matching clause pauses (comma / breath / emphasis word).
- **Short punchy phrase (< 1.5s):** Generate `17` or `25` frames and trim cleanly to the exact transient in final assembly, **or** hold a dramatic beat from the previous shot.

## 3. Exact Duration → Wan 2.1 Frame Count Table (`16 fps`)

Wan 2.1 requires frame counts strictly equal to **`4n + 1`**:

| Formula `4n+1` | Frames | Raw Duration @ 16fps | Best Use |
| :--- | :---: | :---: | :--- |
| `4(4)+1` | `17` | `1.06s` | Hard-hit montage insert / flash cut |
| `4(6)+1` | `25` | `1.56s` | Fast hook cut / accent beat |
| `4(8)+1` | `33` | `2.06s` | Quick action / B-roll beat |
| `4(10)+1` | `41` | `2.56s` | Brisk narration line |
| `4(12)+1` | `49` | `3.06s` | **Sweet spot** for standard storytelling |
| `4(14)+1` | `57` | `3.56s` | Balanced scene with slow camera move |
| `4(16)+1` | `65` | `4.06s` | Dramatic reveal / breathing room |
| `4(18)+1` | `73` | `4.56s` | Slow establishing shot |
| `4(20)+1` | `81` | `5.06s` | **Max safe length** on Colab T4 |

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
