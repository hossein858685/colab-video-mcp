---
name: short-form-hook-director
description: Plan high-retention video scripts, 3-second viral hooks, editorial beat structures, voiceover pacing (2-3 words/sec), and platform 9:16 safe zones before generating shots. Use at the very start of a project or when upgrading a weak opening/script.
---

# Short-Form Hook & Storyboard Director

A technically clean AI render still fails if viewers swipe away in the first 2 seconds. Direct the **story, hook, pacing, and screen composition** before touching ComfyUI.

## 1. The 3-Second Hook Rule

The viewer decides whether to stay or scroll inside **1.5–3.0 seconds**. Avoid slow black fades, greetings, or "In this video...".

Always design **3 hook variants** before locking the opening shot, choosing from proven formats:

| Hook Type | Pattern | Example Opening |
| :--- | :--- | :--- |
| **Pattern Interrupt** | Break expected visual or audio rhythm in frame 1 | Sudden close-up + sub-bass hit + bold statement |
| **Curiosity Gap** | Open an unanswered loop that pays off at the end | "This single mistake ruined an entire empire..." |
| **Contrarian Frame** | Challenge a familiar belief calmly and sharply | "Everyone thinks X happened—the archive says otherwise." |
| **Specific Outcome** | Promise a concrete, verifiable visual reveal | "Watch how a 480p AI clip becomes a 1080p film in 4 steps." |

**Dual-Channel Alignment:** Most short-form viewers start **sound-off**. Pair the **spoken audio hook** with an **aligned on-screen text hook** in the first 2 seconds—never mismatch them.

## 2. Editorial Beat Structure (Modular Pacing)

Every shot must perform a distinct job—add, clarify, intensify, or release information. Cut any shot that doesn't earn its place:

1. **Hook (`0–3s`):** Visual/sound strike that stops the scroll.
2. **Tension / Setup (`3–8s`):** Stakes, mystery, or problem the viewer recognizes.
3. **Reveal / Core Shift (`8–18s`):** First clear presentation of the subject, twist, or hero scene.
4. **Proof / Escalation (`18–35s`):** Contrasting shots (wide → detail → reaction) building momentum.
5. **Emotional Payoff (`last 5–8s`):** Deliver the answer promised by the hook.
6. **CTA / Loop (`final 2–4s`):** Concise call to action—or visually/sonically loop back into frame 1.

## 3. Voiceover Word-Count Rule

Natural narration reads at **2–3 words per second** (comfortably expressive, not rushed):

| Target Video Length | Ideal Word Count |
| :---: | :---: |
| `15s` | `30 – 45` words |
| `20s` | `40 – 60` words |
| `30s` | `60 – 90` words |
| `45s` | `90 – 135` words |
| `60s` | `120 – 180` words |

**Golden Rule:** If the script runs too long, **cut words—not breathing room between shots**.

## 4. Platform 9:16 Safe Zones (`1080 × 1920`)

Instagram Reels, TikTok, and YouTube Shorts cover the edges with UI buttons, usernames, and captions. When composing Stage A first-frame prompts and placing subtitles, keep critical faces and text inside the safe center box:

- **Top danger zone:** top `150–220 px` (search bar / progress / camera icon)
- **Bottom danger zone:** bottom `340–420 px` (caption text, audio ticker, handle)
- **Right danger zone:** right `120–160 px` (like, comment, share, save buttons)
- **Safe subtitle zone:** roughly `y = 1280–1500 px` centered horizontally (with bottom margin `MarginV = 360–440` in ASS).

## 5. Pre-Generation Director Checklist

- [ ] Can a sound-off viewer understand the subject in frame 1?
- [ ] Does the first shot cut or escalate within `2.5s`?
- [ ] Is every beat paired with a clear shot size (`Wide` / `Medium` / `Close-Up`)?
- [ ] Are key faces and text clear of the 9:16 UI safe zones?
- [ ] Is the voiceover paced at `~2–3 words/sec`?
- [ ] Does the ending pay off the exact promise made in the hook?
