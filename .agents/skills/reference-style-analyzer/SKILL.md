---
name: reference-style-analyzer
description: Analyze reference videos and still images to extract a reusable visual Style Bible (color palette, lighting, lens, texture, framing, camera motion, editing rhythm). Use when the user provides reference clips or images and wants newly generated clips to match that exact style.
---

# Reference Style Analyzer

Reverse-engineer the **visual and rhythmic DNA** of reference videos or images into a locked `style_bible.md` that keeps every generated clip faithful to the target aesthetic—without copying copyrighted footage, logos, or specific identities.

## 1. Extract Keyframes From a Reference Video

When given a reference video file, sample representative frames and detect cuts first:

```bash
mkdir -p ref_frames

# Extract 1 frame every 2 seconds (quick visual overview)
ffmpeg -hide_banner -loglevel error -i reference.mp4 -vf "fps=0.5" ref_frames/sample_%03d.jpg

# Detect rough scene cuts to measure editing rhythm (average shot length)
ffmpeg -hide_banner -i reference.mp4 -vf "select='gt(scene,0.3)',showinfo" -f null - 2>&1 \
  | grep -E "pts_time:[0-9.]+" | head -n 40
```

Also inspect total duration, resolution, FPS, and aspect ratio:

```bash
ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height,r_frame_rate,duration \
  -of default=noprint_wrappers=1 reference.mp4
```

## 2. Visual DNA Audit Checklist

Inspect the extracted frames (and any user-supplied reference images) across all **8 locked dimensions**:

1. **Color Palette:** 2–3 dominant colors + 1 accent color (record approximate hex + mood words, e.g., `#1B232B slate teal shadows`, `#D49A4A warm amber practical lights`).
2. **Lighting Style:** Key direction (side/back/top/overhead), hardness (soft diffused vs. crisp hard-edged), shadow density (low-key moody vs. high-key bright), practical light sources (candles, neon, sunlight shafts, torches).
3. **Texture & Medium:** Photorealistic 35mm film, archival documentary, painterly 2D, stylized 3D, grain level, halation, matte vs. glossy surfaces.
4. **Lens & Depth of Field:** Wide epic (`24mm`), natural (`35–50mm`), compressed portrait (`85mm`), shallow bokeh vs. deep focus, subtle vignette.
5. **Composition & Framing:** Rule of thirds, centered symmetrical, negative space reserved for subtitles/text, foreground framing elements (archways, smoke, branches).
6. **Camera Motion Language:** Slow steady push-in, locked tripod, gentle lateral pan, handheld micro-drift, aerial glide—note **speed** (slow/deliberate vs. kinetic/fast).
7. **Editing Rhythm:** Average shot length (ASL) from the scene-cut timestamps (e.g., `2.2s` fast hook, `3.5s` storytelling, `4.5s` contemplative).
8. **Recurring Subject / Environment Anchors:** Era, wardrobe materials, architecture style, weather/atmosphere (dust motes, rain, mist, embers).

## 3. Produce `style_bible.md`

Save this template inside the project folder (`Colab_Video_Outputs/<project_slug>/style_bible.md`) and reuse it verbatim across every prompt in the sequence:

```markdown
# Style Bible: <Project Name>

## Reference Summary
- Source vibe: <1 sentence description>
- Target aspect ratio: `9:16` (`480x832`) / `16:9` (`832x480`)
- Average shot length (ASL): `<X.X>s`
- Camera pacing: <e.g., slow deliberate push-in and locked tripod shots>

## Locked Color & Lighting
- Primary palette: <color 1>, <color 2>, <accent>
- Lighting: <direction + contrast + practical sources>
- Atmosphere: <dust / mist / smoke / rain / clean air>

## Global Style Prefix (prepend to EVERY first-frame & T2V prompt)
<concise 25-45 word English visual descriptor covering medium, lighting, palette, lens, texture>

## Global Motion Rules (for EVERY I2V motion prompt)
- Allowed camera moves: <e.g., slow dolly-in, gentle pan right, static tripod>
- Motion tempo: <subtle / measured / dynamic>
- Forbidden motion: <e.g., whip pans, shaky cam, sudden zooms>

## Global Negative Prompt Lock
blurry, lowres, watermark, text, subtitles, logo, oversaturated, neon plastic look, extra limbs, deformed hands, warped face, flicker, morphing geometry, abrupt zoom, shaky camera

## Subject / Character Anchors (copy verbatim whenever subject appears)
- `<Subject A>`: <exact age, hair, outfit colors, fabric, distinctive prop>
```

## 4. Consistency Rule

Once `style_bible.md` is written:
- Copy the **Global Style Prefix** word-for-word into every shot prompt—never paraphrase it halfway through the project.
- Copy **Subject / Character Anchors** verbatim whenever the same person, vehicle, or landmark returns.
- Hand `style_bible.md` directly to `first-frame-and-i2v-prompts` and `video-continuity-and-assembly`.
