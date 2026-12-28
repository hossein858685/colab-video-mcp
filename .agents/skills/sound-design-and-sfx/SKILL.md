---
name: sound-design-and-sfx
description: Design cinematic audio layers (ambience beds, risers, whooshes, sub-bass impacts, foley), synthesize license-free SFX with peak-offset manifests, and apply J/L-cuts using ffmpeg before final loudness mastering.
---

# Sound Design & SFX Layering

Silent AI clips with a single flat music track always feel synthetic. **Sound design is what glues separate generated shots into one believable physical world.**

## 1. Generate License-Free SFX (`make_sfx.py`)

No external downloads or copyrighted packs needed. Run the bundled stdlib synthesizer to create deterministic 48 kHz stereo WAVs **plus `sfx-manifest.json`** containing each sound's exact measured **`peak_offset_ms`**:

```bash
python3 .agents/skills/sound-design-and-sfx/scripts/make_sfx.py all --out-dir sfx
```

Available kinds: `whoosh`, `reverse-swoosh`, `riser`, `bass-hit`, `thump`, `shimmer`, `ambience-wind`, `ambience-room`.

> **CRITICAL — Peak-Aligned Placement:** `riser` and `reverse-swoosh` peak near their **END**, not at `t=0`. Always compensate with `peak_offset_ms` from `sfx-manifest.json` so the climax lands **on the exact cut frame**:
> ```text
> adelay_ms = max(0, round(cut_time_ms - peak_offset_ms))
> ```

## 2. The 4-Layer Mix Hierarchy & Audibility Calibration

| Layer | Role | Target Relative Level |
| :--- | :--- | :---: |
| **1. Voiceover / Dialogue** | Primary story driver — always crisp and upfront | `-6 to -12 dB` |
| **2. Spot SFX (Impacts / Whooshes / Foley)** | Accentuate cuts, reveals, and physical motion | Median **`-8 to -12 dB`** under VO+BGM *(below `-20 dB` sounds flat!)* |
| **3. Music Bed (BGM)** | Emotional pacing (ducked `12–18 dB` under voice) | `-20 to -26 dB` |
| **4. Continuous Ambience Bed** | Unifies disparate AI shots (wind, rain, room tone) | `-26 to -34 dB` |

## 3. Motivated Sound Cues & J/L-Cuts

- **Opening Hook (`0.0s`):** Short `bass-hit` or `thump` to stop the scroll immediately.
- **Scene Transition / Speed Cut:** `whoosh` peaking exactly on the cut point.
- **Major Reveal / Twist:** `riser` ending sharply on the cut + `bass-hit` + brief reverb tail.
- **J-Cut (Audio Leads):** Bring the *next* scene's ambience or spoken line in `0.2–0.5s` **before** the visual cut.
- **L-Cut (Audio Trails):** Let the *previous* scene's sound linger `0.2–0.5s` **after** the visual cut.
- **Avoid:** Spamming loud whooshes on every single cut—save big hits for high-energy moments.

## 4. Layering SFX at Exact Timestamps (`ffmpeg`)

Example: combine `voiceover.mp3`, continuous `sfx/ambience-wind.wav`, a `whoosh.wav` whose peak aligns at `2.40s` (say `peak_offset_ms = 320` → `adelay = 2080`), and a `bass-hit.wav` at `8.00s`:

```bash
ffmpeg -hide_banner -y \
  -i audio/voiceover.mp3 \
  -stream_loop -1 -i sfx/ambience-wind.wav \
  -i sfx/whoosh.wav \
  -i sfx/bass-hit.wav \
  -filter_complex "\
    [0:a]highpass=f=80,volume=1.0[vo];\
    [1:a]volume=0.06,afade=t=in:st=0:d=1.0[amb];\
    [2:a]adelay=2080|2080,volume=0.35[w1];\
    [3:a]adelay=8000|8000,volume=0.45[hit1];\
    [vo][amb][w1][hit1]amix=inputs=4:duration=first:normalize=0,\
    alimiter=limit=0.95[out]" \
  -map "[out]" -ar 48000 -ac 2 \
  normalized/premix_audio.wav
```

- `normalize=0` prevents `amix` from artificially dropping your voiceover volume when adding SFX layers.
- Finish with `alimiter=limit=0.95` so the subsequent two-pass `loudnorm` stays in `linear=true` mode.
- **Prefer speech-timed ducking envelopes** when you have exact speech timestamps; fall back to `sidechaincompress` when you do not.

## 5. Audio Hygiene & Verification Rules

- **Filenames are not evidence:** A file named `voiceover.wav` might contain music or silence. Verify speech/duration with `ffprobe` or playback before mixing.
- Never leave dead digital silence between narration clauses—keep a quiet ambience bed (`-30 dB`) so cuts feel intentional.
- Check that ducked music sits **`12–18 dB` under voice** during speech windows and remains clear at ~30% playback volume.
- Export premix stems as uncompressed WAV (`48 kHz`, stereo) before final AAC encoding.

## 6. Sources
- Peak-offset manifest & SFX audibility calibration patterns inspired by `salomonMuriel/media-production-skills` (`foley.py`, `mix.py`).
- Ducking & filename-verification checks inspired by `vidmoat/skills` (`audio-ducking`).
