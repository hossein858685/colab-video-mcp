#!/usr/bin/env python3
"""Validate ASS or SRT captions for mobile readability, timing hygiene,
safe-zone margins, and Persian/Arabic RTL pitfalls (Python stdlib only).
"""

import argparse
import json
import re
import sys
from pathlib import Path

ASS_TIME_RE = re.compile(r"^(\d+):(\d{2}):(\d{2})\.(\d{2})$")
SRT_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})$")
PERSIAN_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
LATIN_WORD_RE = re.compile(r"[A-Za-z]{3,}")
ASS_TAG_RE = re.compile(r"\{[^}]*\}")
INVISIBLE_CHARS_RE = re.compile(r"[\u200b\u200c\u200d\u200e\u200f\u202a-\u202e\u2066-\u2069\u064b-\u065f\u0670]")
BIDI_ISOLATE_RE = re.compile(r"\u2066[^\u2066\u2069]*\u2069")


def visible_len(text: str) -> int:
    """Measure visible character count excluding ZWNJ, bidi marks, and Arabic/Persian diacritics."""
    return len(INVISIBLE_CHARS_RE.sub("", text))


def parse_ass_time(text: str) -> float:
    m = ASS_TIME_RE.match(text.strip())
    if not m:
        raise ValueError(f"Invalid ASS timestamp: {text}")
    h, mn, s, cs = map(int, m.groups())
    return h * 3600 + mn * 60 + s + cs / 100.0


def parse_srt_time(h: str, mn: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(mn) * 60 + int(s) + int(ms) / 1000.0


def strip_ass_tags(text: str) -> str:
    return ASS_TAG_RE.sub("", text).replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ")


def load_ass(raw: str) -> tuple[list[dict], list[dict]]:
    cues: list[dict] = []
    style_issues: list[dict] = []
    section = ""
    style_fields: list[str] = []
    event_fields: list[str] = []
    play_res_x = 1080
    play_res_y = 1920

    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith(";"):
            continue
        if s.startswith("[") and s.endswith("]"):
            section = s.lower()
            continue

        if section == "[script info]":
            if s.lower().startswith("playresx:"):
                raw_x = s.split(":", 1)[1].strip()
                try:
                    play_res_x = int(raw_x)
                except ValueError:
                    style_issues.append({"level": "warn", "code": "BAD_PLAYRES", "message": f"Invalid PlayResX value: {raw_x!r}."})
            elif s.lower().startswith("playresy:"):
                raw_y = s.split(":", 1)[1].strip()
                try:
                    play_res_y = int(raw_y)
                except ValueError:
                    style_issues.append({"level": "warn", "code": "BAD_PLAYRES", "message": f"Invalid PlayResY value: {raw_y!r}."})

        elif section == "[v4+ styles]":
            if s.startswith("Format:"):
                style_fields = [x.strip() for x in s.split(":", 1)[1].split(",")]
            elif s.startswith("Style:") and style_fields:
                vals = [x.strip() for x in s.split(":", 1)[1].split(",", len(style_fields) - 1)]
                row = dict(zip(style_fields, vals))
                if play_res_y >= 1600 and play_res_x <= 1200:
                    margin_v = int(float(row.get("MarginV", "0") or 0))
                    margin_r = int(float(row.get("MarginR", "0") or 0))
                    margin_l = int(float(row.get("MarginL", "0") or 0))
                    if margin_v < 320:
                        style_issues.append({
                            "level": "warn",
                            "code": "SAFE_ZONE_BOTTOM",
                            "message": f"Style '{row.get('Name', '')}' MarginV={margin_v} < 320px (risks 9:16 bottom UI overlap).",
                        })
                    if margin_r < 90:
                        style_issues.append({
                            "level": "warn",
                            "code": "SAFE_ZONE_RIGHT",
                            "message": f"Style '{row.get('Name', '')}' MarginR={margin_r} < 90px (risks 9:16 right-side icon overlap).",
                        })
                    if margin_l < 90:
                        style_issues.append({
                            "level": "warn",
                            "code": "SAFE_ZONE_LEFT",
                            "message": f"Style '{row.get('Name', '')}' MarginL={margin_l} < 90px (risks 9:16 left-edge clipping).",
                        })

        elif section == "[events]":
            if s.startswith("Format:"):
                event_fields = [x.strip() for x in s.split(":", 1)[1].split(",")]
            elif s.startswith("Dialogue:") and event_fields:
                vals = s.split(":", 1)[1].strip().split(",", len(event_fields) - 1)
                row = dict(zip(event_fields, vals))
                start = parse_ass_time(row["Start"])
                end = parse_ass_time(row["End"])
                text = strip_ass_tags(row.get("Text", "")).strip()
                cues.append({"index": len(cues) + 1, "start": start, "end": end, "text": text})

    return cues, style_issues


def load_srt(raw: str) -> tuple[list[dict], list[dict]]:
    cues: list[dict] = []
    parse_issues: list[dict] = []
    blocks = re.split(r"\n\s*\n", raw.replace("\r\n", "\n").strip()) if raw.strip() else []
    for block_idx, block in enumerate(blocks, start=1):
        lines = [l for l in block.splitlines() if l.strip()]
        if not lines:
            continue
        ts_idx = 1 if (len(lines) >= 2 and lines[0].strip().isdigit()) else 0
        if ts_idx >= len(lines):
            parse_issues.append({"level": "warn", "code": "BAD_SRT_BLOCK", "message": f"SRT block {block_idx}: missing timestamp line."})
            continue
        m = SRT_TIME_RE.match(lines[ts_idx].strip())
        if not m:
            parse_issues.append({"level": "warn", "code": "BAD_SRT_BLOCK", "message": f"SRT block {block_idx}: invalid timestamp '{lines[ts_idx].strip()}'."})
            continue
        start = parse_srt_time(*m.groups()[:4])
        end = parse_srt_time(*m.groups()[4:])
        text = "\n".join(lines[ts_idx + 1 :]).strip()
        cues.append({"index": len(cues) + 1, "start": start, "end": end, "text": text})
    return cues, parse_issues


def validate_cues(
    cues: list[dict],
    fps: float,
    max_cps: float,
    max_chars: int,
    max_lines: int,
    min_dur: float,
    max_dur: float,
) -> list[dict]:
    issues: list[dict] = []
    frame_sec = 1.0 / max(fps, 1.0)
    prev_end: float | None = None

    for cue in cues:
        idx = cue["index"]
        start = cue["start"]
        end = cue["end"]
        dur = end - start
        lines = [l.strip() for l in cue["text"].splitlines() if l.strip()]
        flat = " ".join(lines)
        char_count = visible_len(flat)

        if dur <= 0:
            issues.append({"level": "error", "code": "BAD_DURATION", "cue": idx, "message": f"Cue {idx}: end <= start ({dur:.2f}s)."})
            continue

        if dur < min_dur:
            issues.append({"level": "warn", "code": "TOO_SHORT", "cue": idx, "message": f"Cue {idx}: duration {dur:.2f}s < {min_dur:.2f}s (flicker risk)."})
        if dur > max_dur:
            issues.append({"level": "warn", "code": "TOO_LONG", "cue": idx, "message": f"Cue {idx}: duration {dur:.2f}s > {max_dur:.2f}s (split cue)."})

        cps = char_count / dur
        if cps > max_cps:
            issues.append({"level": "warn", "code": "HIGH_CPS", "cue": idx, "message": f"Cue {idx}: {cps:.1f} chars/sec > {max_cps:.1f} (split or extend cue)."})

        if len(lines) > max_lines:
            issues.append({"level": "warn", "code": "TOO_MANY_LINES", "cue": idx, "message": f"Cue {idx}: {len(lines)} lines > max {max_lines}."})

        for ln in lines:
            ln_len = visible_len(ln)
            if ln_len > max_chars:
                issues.append({"level": "warn", "code": "LINE_TOO_WIDE", "cue": idx, "message": f"Cue {idx}: line len {ln_len} > {max_chars} chars."})

        # Mixed RTL/LTR hazard & balanced Unicode isolate check
        if flat.count("\u2066") != flat.count("\u2069"):
            issues.append({
                "level": "warn",
                "code": "BIDI_UNBALANCED",
                "cue": idx,
                "message": f"Cue {idx}: unbalanced bidi isolate markers (\\u2066 count != \\u2069 count).",
            })
        elif PERSIAN_ARABIC_RE.search(flat) and LATIN_WORD_RE.search(flat):
            outside_isolates = BIDI_ISOLATE_RE.sub("", flat)
            if LATIN_WORD_RE.search(outside_isolates) and "\u200f" not in outside_isolates and "\u200e" not in outside_isolates:
                issues.append({
                    "level": "warn",
                    "code": "BIDI_MIXED",
                    "cue": idx,
                    "message": f"Cue {idx}: mixes Persian/Arabic and English without balanced bidi isolate (\\u2066..\\u2069 or \\u200f).",
                })

        if prev_end is not None:
            gap = start - prev_end
            if gap < -0.001:
                issues.append({"level": "error", "code": "OVERLAP", "cue": idx, "message": f"Cue {idx}: overlaps previous cue by {abs(gap):.2f}s."})
            elif 0.001 < gap < (frame_sec * 1.9):
                issues.append({
                    "level": "warn",
                    "code": "ONE_FRAME_GAP",
                    "cue": idx,
                    "message": f"Cue {idx}: gap {gap*1000:.0f}ms (<2 frames @ {fps:.0f}fps) causes visible flash.",
                })
        prev_end = end

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ASS/SRT captions for mobile readability and RTL safety.")
    parser.add_argument("captions", type=Path, help="Path to .ass or .srt file")
    parser.add_argument("--fps", type=float, default=30.0, help="Target video FPS for gap check (default: 30)")
    parser.add_argument("--max-cps", type=float, default=17.0, help="Max reading speed chars/sec (default: 17)")
    parser.add_argument("--max-chars", type=int, default=32, help="Max chars per line for 9:16 mobile (default: 32)")
    parser.add_argument("--max-lines", type=int, default=2, help="Max visible lines per cue (default: 2)")
    parser.add_argument("--min-dur", type=float, default=1.0, help="Min cue duration sec (default: 1.0)")
    parser.add_argument("--max-dur", type=float, default=6.0, help="Max cue duration sec (default: 6.0)")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on warnings too (default: fail only on errors)")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output")
    args = parser.parse_args()

    if not args.captions.is_file():
        print(f"Error: file not found: {args.captions}", file=sys.stderr)
        return 1

    raw_bytes = args.captions.read_bytes()
    issues: list[dict] = []
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        issues.append({"level": "warn", "code": "UTF8_BOM", "message": "File has UTF-8 BOM; save without BOM for libass compatibility."})
        raw_bytes = raw_bytes[3:]
    raw_text = raw_bytes.decode("utf-8", errors="replace")

    ext = args.captions.suffix.lower()
    if ext == ".ass":
        cues, style_issues = load_ass(raw_text)
        issues.extend(style_issues)
    elif ext == ".srt":
        cues, parse_issues = load_srt(raw_text)
        issues.extend(parse_issues)
    else:
        print(f"Error: unsupported extension '{ext}' (use .ass or .srt).", file=sys.stderr)
        return 1

    issues.extend(validate_cues(cues, args.fps, args.max_cps, args.max_chars, args.max_lines, args.min_dur, args.max_dur))
    errors = sum(1 for i in issues if i["level"] == "error")
    warnings = sum(1 for i in issues if i["level"] == "warn")
    passed = (errors == 0) and (not args.strict or warnings == 0)

    report = {
        "file": args.captions.name,
        "cue_count": len(cues),
        "errors": errors,
        "warnings": warnings,
        "passed": passed,
        "issues": issues,
    }
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {args.captions.name}: {len(cues)} cues, {errors} errors, {warnings} warnings")
        for it in issues:
            print(f"  - [{it['level'].upper()}] {it['code']}: {it['message']}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
