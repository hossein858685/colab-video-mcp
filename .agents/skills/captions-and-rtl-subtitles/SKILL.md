---
name: captions-and-rtl-subtitles
description: Style, validate, and burn clean, high-retention subtitles and kinetic captions (including Persian/Arabic RTL shaping rules) inside 9:16 safe zones using ASS and ffmpeg. Use when adding captions or on-screen hooks during final mastering.
---

# Captions & Persian RTL Subtitles

Most short-form viewers begin **sound-off**. Clean, high-contrast captions inside the platform safe zone dramatically boost watch time and completion rate.

## 1. Typography & Readability Rules (Reels / Shorts / TikTok)

- **Line Length:** Short punchy chunks—**3–5 words per line**, maximum **2 lines** visible at once.
- **Font Choice:** Clean bold sans-serif. For Persian/RTL use **Vazirmatn**, **IRANSans**, or **Noto Sans Arabic**. `setup.sh` automatically installs **Vazirmatn v33.003** into `/usr/local/share/fonts/vazirmatn` (when `INSTALL_PERSIAN_FONT=1`).
- **Contrast:** Pure white (`#FFFFFF`) or warm gold accent (`#F5C542`) for highlighted keywords, with a **dark outline (`3–4 px`)** and soft shadow (`1–2 px`) so text reads clearly over bright or busy AI frames.
- **Safe Zone Placement (`1080×1920`):** Set bottom margin `MarginV` around `360–440` so captions sit cleanly **above** the Instagram/TikTok caption bar and handle. Leave `MarginR` / `MarginL` at `90–140` to stay clear of right-side action buttons.
- **Timing:** Sync entry/exit tightly to spoken phrases; avoid flashing single words faster than `0.25s`.

## 2. Persian / RTL Shaping Rules (Critical!)

- Always save `.srt` and `.ass` files in **UTF-8** (without BOM).
- **Never** manually reverse Persian text characters or apply `arabic_reshaper` when burning with modern `libass` / `ffmpeg`—`libass` uses **HarfBuzz + FriBidi** automatically to join letters and order RTL properly.
- Verify your `ffmpeg` build includes `libass` + HarfBuzz:
  ```bash
  ffmpeg -buildconf 2>&1 | grep -E "enable-libass|enable-libharfbuzz|enable-libfribidi"
  ```
- If Persian punctuation (`؟`, `.`, `!`, `:`) jumps to the wrong side of a line, wrap the line with a Unicode Right-to-Left Mark (`\u200F`) or keep short clean clauses without trailing mixed English words on the same line.
- Avoid mixing long English brand names inside Persian RTL phrases; put English terms on their own short line or isolate with `\u2066...\u2069` (LRI/PDI).

## 3. Ready-to-Use ASS Style Template (`1080 × 1920`)

Save as `captions.ass`:

```ini
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Vazirmatn,64,&H00FFFFFF,&H0042C5F5,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,110,140,400,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:02.20,Default,,0,0,0,,{\k45}این {\k55}اشتباه {\k60}همه {\k60}چیز را تغییر داد
```

- `PrimaryColour` is `&HAABBGGRR` (note BGR order: gold `#F5C542` → `&H0042C5F5`).
- `{\k<centiseconds>}` enables clean **karaoke word-by-word highlight** transitioning from `SecondaryColour` to `PrimaryColour`.
- `Alignment=2` = bottom-center, anchored `400 px` above the bottom edge.

## 4. Burn Captions Into Master Video (`ffmpeg`)

Burn captions onto the **graded 1080p video** (before or during the final export mux—never upscale low-res burned text from 480p!):

```bash
ffmpeg -hide_banner -y \
  -i normalized/graded_master.mp4 \
  -vf "ass=captions.ass:fontsdir=/path/to/fonts" \
  -c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p \
  -an normalized/graded_captioned.mp4
```

Then mux `normalized/graded_captioned.mp4` with `normalized/audio_master.m4a` in `final-render-mastering`.

## 5. Spot-Check Gate

Extract at least **2 frames** with active Persian captions and visually verify:
- Letters are properly joined (not disconnected or mirrored).
- No text overlaps the bottom/right platform UI danger zones.
- No typos, clipped edges, or missing glyphs (tofu boxes `□`).
