---
name: sound-design-and-sfx
description: Design cinematic audio layers (ambience beds, risers, whooshes, sub-bass impacts, foley) and J-cuts/L-cuts using ffmpeg to make AI-generated videos feel cohesive and professional. Use between video-continuity-and-assembly and final-render-mastering.
---

# Sound Design & SFX Layering

Silent AI clips with a single flat music track always feel synthetic. **Sound design is what glues separate generated shots into one believable physical world.**

## 1. The 4-Layer Mix Hierarchy

Balance levels cleanly before final `-14 LUFS` mastering:

| Layer | Role | Target Relative Level |
| :--- | :--- | :---: |
| **1. Voiceover / Dialogue** | Primary story driver — always crisp and upfront | `-6 to -12 dB` |
| **2. Spot SFX (Impacts / Whooshes / Foley)** | Accentuate cuts, reveals, and physical motion | `-10 to -16 dB` |
| **3. Music Bed (BGM)** | Emotional pacing (ducked under VO with sidechain) | `-20 to -26 dB` |
| **4. Continuous Ambience Bed** | Unifies disparate AI shots (wind, rain, fire, room tone) | `-26 to -34 dB` |

## 2. Motivated Sound Cues (When to Place SFX)

- **Opening Hook (`0.0s`):** Short sub-bass hit or crisp percussive accent to stop the scroll immediately.
- **Scene Transition / Speed Cut:** Soft **whoosh** peaking exactly on the cut point (start it `0.15–0.25s` before the cut).
- **Major Reveal / Twist:** **Riser** (`1.0–2.0s` leading in) ending sharply on a clean **impact / boom** + brief silence tail for drama.
- **Physical Motion:** Subtle foley matching on-screen action (cloth flutter, footsteps, crackling embers, distant thunder, water lap).
- **Avoid:** Spamming loud whooshes on every single cut—save big hits for high-energy moments so they keep their punch.

## 3. J-Cuts & L-Cuts (Invisible Pro Editing)

Instead of hard-switching video and audio at the exact same millisecond:

- **J-Cut (Audio Leads):** Bring the *next* scene's ambience or spoken line in `0.2–0.5s` **before** the visual cut. Pulls the viewer smoothly forward.
- **L-Cut (Audio Trails):** Let the *previous* scene's sound or reverb linger `0.2–0.5s` **after** the visual cut. Softens abrupt transitions between AI scenes.

## 4. Layering SFX at Exact Timestamps (`ffmpeg`)

Example: combine `voiceover.mp3`, subtle continuous `ambience.wav`, a `whoosh.wav` peaking at `2.40s` (starting at `2150 ms`), and an `impact.wav` at `8.00s` (`8000 ms`):

```bash
ffmpeg -hide_banner -y \
  -i audio/voiceover.mp3 \
  -stream_loop -1 -i sfx/wind_ambience.wav \
  -i sfx/whoosh.wav \
  -i sfx/impact.wav \
  -filter_complex "\
    [0:a]volume=1.0[vo];\
    [1:a]volume=0.06,afade=t=in:st=0:d=1.0[amb];\
    [2:a]adelay=2150|2150,volume=0.35[w1];\
    [3:a]adelay=8000|8000,volume=0.45[hit1];\
    [vo][amb][w1][hit1]amix=inputs=4:duration=first:normalize=0,\
    alimiter=limit=0.95[out]" \
  -map "[out]" -ar 48000 -ac 2 \
  normalized/premix_audio.wav
```

- `adelay=<ms>|<ms>` places mono/stereo SFX at the exact millisecond (both L and R channels).
- `normalize=0` prevents `amix` from artificially dropping your voiceover volume when adding SFX layers!
- Always finish with `alimiter=limit=0.95` before feeding `premix_audio.wav` into `final-render-mastering`'s `loudnorm=I=-14:TP=-1.5:LRA=11` pass.

## 5. Audio Hygiene Rules

- Cut harsh low-end rumble from voiceover if present (`highpass=f=80`).
- Never leave dead digital silence between narration clauses—keep a very quiet continuous ambience bed (`-30 dB`) so cuts feel intentional and organic.
- Export premix stems as uncompressed WAV (`48 kHz`, stereo) before the final AAC encode to avoid double-compression artifacts.
