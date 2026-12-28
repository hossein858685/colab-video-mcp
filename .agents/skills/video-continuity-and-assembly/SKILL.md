---
name: video-continuity-and-assembly
description: Keep multi-clip AI videos cohesive, visually consistent, and professionally directed across every cut. Use when generating clips chunk-by-chunk, checking clip quality, chaining frames, fixing mismatched shots, or preparing clips for final mastering.
---

# Video Continuity & Chunk-by-Chunk Assembly

The difference between a "random AI clip montage" and a **professional cohesive film** is disciplined continuity between chunks. Apply these rules from `shot_01` through the final shot.

## 1. The 6 Continuity Locks

1. **Style Bible Prefix Lock:** Every shot prompt starts with the exact verbatim **Global Style Prefix** and uses the exact **Global Negative Prompt Lock** from `style_bible.md`.
2. **Resolution & FPS Lock:** Every clip in a project shares identical dimensions (`480×832`, `832×480`, or `640×640`) and native frame rate (`16 fps` for Wan 2.1, `24 fps` for Wan 2.2 TI2V-5B). Never mix landscape and vertical generations or mixed model FPS in the same sequence.
3. **Character / Prop Anchor Lock:** Copy the subject's verbatim anchor string (age, hair, outfit color, fabric, prop) into every shot where they appear.
4. **Screen Direction & 180° Rule:** If a subject moves or looks **left-to-right** in `shot_03`, keep them moving/looking left-to-right in `shot_04` unless an intentional neutral/re-establishing cut resets direction.
5. **Shot-Size Rhythm:** Avoid cutting between two nearly identical medium shots back-to-back (looks like a jump cut / glitch). Alternate deliberately:
   - `Wide` (context) → `Medium` (action) → `Close-Up` (emotion/detail) → `Wide/Insert` (reset).
6. **Luminance & Color Continuity:** Watch for sudden exposure or temperature jumps (e.g., cold blue shadow clip straight into warm orange clip) unless motivated by the story or audio drop. Plan a unified grading pass in `final-render-mastering`.

## 2. Scene / Segment Hierarchy & Keyframe Rules

Separate **Scenes** (continuous narrative/camera setup units) from **Segments** (3–5s technical Wan chunks within a scene):

- `cut` → Camera angle or location changes → **Generated** new first frame (or fresh T2V clip).
- `continuous` → Exact same shot continues → **See CRITICAL rule below!**
- `fade` / `dissolve` → Time skip or emotional bridge → **Generated** new first frame.

> **CRITICAL — Character Scenes & `extracted` Keyframes:** If **ANY part of a character** is visible (face, hands, clothing, silhouette), **do NOT chain via `extracted` last-frame images**. Repeated extraction loses identity anchoring and causes costume/color drift. Re-generate a fresh keyframe anchored to the locked character reference/prompt instead.

| Scene Type | Transition | Keyframe Strategy | Why |
| :--- | :--- | :--- | :--- |
| Landscape / object only (no characters) | `continuous` | `extracted` (max 4–6 hops) | Preserves framing/atmosphere smoothly |
| Character visible (even hands/clothes) | `continuous` | `generated` (re-anchored) | Prevents identity & wardrobe drift |
| Any scene | `cut` / `fade` / `dissolve` | `generated` (fresh) | Peak sharpness, zero VAE decay |

## 3. Chunk-by-Chunk Generation Workflow

1. **Generate `shot_01` first** as the visual anchor for the entire video. Verify it matches `style_bible.md` before spending GPU time on later shots.
2. **Record the winning seed** if the lighting, grain, and color response feel ideal—keep sampler/CFG settings identical for sibling shots.
3. **Landscape-Only Last-Frame Extraction (when safe):**
   ```bash
   ffmpeg -hide_banner -loglevel error -sseof -0.1 \
     -i clips/shot_02_v1.mp4 -frames:v 1 -q:v 2 frames/shot_03_first.png
   ```
   Inspect the extracted PNG first to make sure Wan did not emit a soft/blank trailing frame.
4. **Contact-Sheet Visual QA:** Generate a single `4×3` tiled overview via `qa_video.py --no-audio --contact-sheet qa_grid.jpg` (from `final-render-mastering`) to spot exposure/color/style mismatches across the entire reel in one glance.

## 4. Transition Strategy (Do Not Overuse Effects)

- **Hard Cut (`cut`):** Default for ~80–90% of professional cuts—especially on narration clauses, action hits, and drum transients.
- **Short Cross-Dissolve (`0.25s – 0.45s`):** Use only for time skips, soft emotional shifts, or dreamy atmospheric sequences.
- **Match-on-Action / Motion Cut:** End `shot_N` mid-motion (e.g., dust sweeping right) and start `shot_N+1` continuing that same directional momentum.
- **Avoid:** Cheesy spinning wipes, glitch flashes on calm narration, or inconsistent transition durations.

## 5. Per-Clip QA Scorecard (Run Before Final Render)

Inspect each generated clip (`shot_XX_v1.mp4`) and mark **PASS** or **RE-ROLL**:

| Check | PASS Criteria | If FAIL |
| :--- | :--- | :--- |
| Duration | Matches `target_sec` (plus transition pad if crossfading) | Re-generate with exact `wan_frames` |
| Sharpness & Stability | No heavy strobe flicker or mushy blur | Lower CFG slightly / simplify motion prompt |
| Anatomy / Geometry | Clean face, hands, and solid architecture | Re-roll with new seed or wider framing |
| Motion Quality | Natural physics, single smooth camera move | Cut competing verbs from prompt |
| Style Match | Palette, lighting mood, and grain match `shot_01` | Re-apply verbatim Style Prefix |
| Start/End Usability | Clean first & last 0.2s (no abrupt morphing) | Trim bad tail frames or re-roll |

**Rule:** Never regenerate the whole project for one weak shot. Increment only that shot's version (`shot_04_v2.mp4`), re-verify, and leave passing shots untouched.
