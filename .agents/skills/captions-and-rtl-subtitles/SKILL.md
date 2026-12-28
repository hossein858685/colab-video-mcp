---
name: captions-and-rtl-subtitles
description: Style, validate, and burn clean, high-retention subtitles and kinetic captions (including Persian/Arabic RTL shaping rules and no-libass fallback) inside 9:16 safe zones using ASS/SRT and ffmpeg.
---

# Captions & Persian RTL Subtitles

Most short-form viewers begin **sound-off**. Clean, high-contrast captions inside the platform safe zone dramatically boost watch time and completion rate.

## 1. Quantitative Mobile Readability Standards

| Setting | Default (`1080×1920` 9:16) | Why |
| :--- | :--- | :--- |
| **Lines per cue** | `≤ 2` | A 3rd line covers the subject and slows reading |
| **Characters per line** | `≤ 32` (`42` on 16:9) | Keeps line inside **`900 px` safe width** at `64 px` font |
| **Reading speed (CPS)** | `≤ 17 chars/sec` (~160–180 WPM) | Split or extend the cue — **never shrink font to fit** |
| **Cue duration** | `1.0s min` / `6.0s max` | `<1s` flickers; `>6s` makes viewers re-read |
| **Gap between cues** | `0` or **`≥ 2 frames`** | A 1-frame gap flashes visibly |
| **Font & Size** | **Vazirmatn** Bold/SemiBold, `64–72 px` | `setup.sh` installs `Vazirmatn v33.003` in `/usr/local/share/fonts/vazirmatn` |
| **Contrast & Highlight** | `#F2F2F2` + `3–5 px` dark outline (or 70–80% opaque dark box) | Clears WCAG 4.5:1 over busy AI footage; use **one** accent color for karaoke active word |
| **Safe Margins** | `MarginV=400`, `MarginR=140`, `MarginL=110` | Clears bottom caption bar & right-side icon rail |

## 2. Word-Level Timing & Clause Breaking

- **Never rely on coarse segment timestamps** for karaoke (`\k`) — they drift late during continuous speech. Always align from **word-level timestamps** (e.g., `faster-whisper`) or verify each cue manually.
- Break lines at clause boundaries: after punctuation, before conjunctions/prepositions. Never split a preposition/article from its noun or a number from its unit.

## 3. Persian / RTL Shaping Rules (Critical!)

- Always save `.srt` and `.ass` in **UTF-8 without BOM**.
- **Never** manually reverse Persian text or run `arabic_reshaper` when burning with modern `libass` / `ffmpeg` — `libass` uses **HarfBuzz + FriBidi** automatically.
- Verify `libass` + HarfBuzz support:
  ```bash
  ffmpeg -buildconf 2>&1 | grep -E "enable-libass|enable-libharfbuzz|enable-libfribidi"
  ```
- Isolate embedded English words inside Persian RTL lines with Unicode LRI/PDI (`\u2066...\u2069`), or put English terms on their own short line so punctuation doesn't jump.

## 4. Validate Before Burning (`check_captions.py`)

Run the bundled stdlib validator to catch CPS spikes, overlaps, 1-frame flashes, BOMs, 9:16 safe-zone margin violations (`MarginV`, `MarginR`, `MarginL`), and unisolated/unbalanced mixed RTL/LTR strings (Persian ZWNJ, bidi marks, and diacritics are excluded from visible character counts):

```bash
python3 .agents/skills/captions-and-rtl-subtitles/scripts/check_captions.py captions.ass --fps 30
```

Add `--strict` to fail on warnings, or `--json` for automated pipelines.

## 5. Ready-to-Use ASS Template (`1080 × 1920`)

```ini
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Vazirmatn,64,&H00F2F2F2,&H0042C5F5,&H00000000,&HB0000000,-1,0,0,0,100,100,0,0,1,4,2,2,110,140,400,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:02.20,Default,,0,0,0,,{\k45}این {\k55}اشتباه {\k60}همه {\k60}چیز را تغییر داد
```

Burn onto the **graded 1080p video** (never upscale burned text from 480p!):

```bash
ffmpeg -hide_banner -y \
  -i normalized/graded_master.mp4 \
  -vf "ass=captions.ass:fontsdir=/usr/local/share/fonts/vazirmatn" \
  -c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p \
  -an normalized/graded_captioned.mp4
```

### No-`libass` Fallback (Minimal FFmpeg Builds)
If your `ffmpeg` build lacks `libass` / HarfBuzz, render each caption cue to a transparent rounded-box PNG using **Pillow** (with `raqm` / HarfBuzz shaping enabled) and composite onto the video with `ffmpeg`'s `overlay=enable='between(t,start,end)'` filter.

## 6. Spot-Check Gate

Inspect at least **2 frames** with active Persian captions: joined glyphs (not disconnected/reversed), zero tofu boxes (`□`), clear contrast, and clear of 9:16 UI edges.

## 7. Sources
- Readability defaults (`≤17 cps`, `1–6s`, `≥2-frame gap`, `#F2F2F2`) adapted from `vidmoat/skills` (`caption-styling`).
- Pillow `overlay` fallback & word-level timing rule adapted from `zarazhangrui/bilingual-subtitles`.
