#!/usr/bin/env python3
"""Analyze an audio file using ffmpeg/ffprobe and emit a Wan 2.1 shotlist draft.

Outputs speech/sound segments derived from silencedetect, splits segments
longer than --max-shot seconds, and calculates valid Wan 2.1 frame counts
(4n + 1 at 16 fps).
"""

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path


def probe_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(result.stdout.strip())


def detect_silences(audio_path: Path, noise_db: float, min_silence: float) -> list[tuple[float, float]]:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        str(audio_path),
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    output = result.stderr

    starts: list[float] = []
    silences: list[tuple[float, float]] = []

    for line in output.splitlines():
        m_start = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m_start:
            starts.append(float(m_start.group(1)))
            continue
        m_end = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m_end and starts:
            silences.append((starts.pop(0), float(m_end.group(1))))

    return silences


def build_segments(total: float, silences: list[tuple[float, float]], min_shot: float, max_shot: float) -> list[tuple[float, float]]:
    """Build contiguous cut points centered inside pauses, then enforce min/max lengths."""
    cut_points = [0.0]
    for s_start, s_end in silences:
        mid = round((s_start + s_end) / 2.0, 2)
        if mid - cut_points[-1] >= min_shot and total - mid >= 0.8:
            cut_points.append(mid)
    cut_points.append(round(total, 2))

    # Split any segment longer than max_shot into evenly balanced pieces.
    refined: list[tuple[float, float]] = []
    for a, b in zip(cut_points, cut_points[1:]):
        dur = b - a
        if dur <= max_shot:
            refined.append((round(a, 2), round(b, 2)))
        else:
            parts = math.ceil(dur / max_shot)
            step = dur / parts
            for i in range(parts):
                p_start = round(a + i * step, 2)
                p_end = round(b if i == parts - 1 else a + (i + 1) * step, 2)
                refined.append((p_start, p_end))
    return refined


def wan_frame_count(target_sec: float, fps: int = 16, pad_frames: int = 0, max_frames: int = 81) -> int:
    """Round up to the nearest valid Wan 2.1 frame count (4n + 1)."""
    raw = math.ceil(target_sec * fps) + pad_frames
    n = max(4, math.ceil((raw - 1) / 4))
    frames = 4 * n + 1
    return min(frames, max_frames)


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze audio pauses and emit a Wan 2.1 shotlist JSON draft.")
    parser.add_argument("audio", type=Path, help="Input audio file (mp3, wav, m4a, etc.)")
    parser.add_argument("--noise-db", type=float, default=-32.0, help="Silence threshold in dB (default: -32)")
    parser.add_argument("--min-silence", type=float, default=0.25, help="Minimum silence duration in seconds (default: 0.25)")
    parser.add_argument("--min-shot", type=float, default=1.5, help="Minimum shot length before accepting a cut (default: 1.5)")
    parser.add_argument("--max-shot", type=float, default=4.8, help="Maximum shot length before splitting (default: 4.8)")
    parser.add_argument("--pad-frames", type=int, default=4, help="Extra frames buffer for transitions (default: 4)")
    parser.add_argument("--aspect", choices=["9:16", "16:9", "1:1"], default="9:16", help="Target aspect ratio")
    parser.add_argument("--output", type=Path, default=None, help="Output JSON path (stdout if omitted)")
    args = parser.parse_args()

    if not args.audio.is_file():
        print(f"Error: file not found: {args.audio}", file=sys.stderr)
        return 1

    res_map = {"9:16": [480, 832], "16:9": [832, 480], "1:1": [624, 624]}
    total = probe_duration(args.audio)
    silences = detect_silences(args.audio, args.noise_db, args.min_silence)
    segments = build_segments(total, silences, args.min_shot, args.max_shot)

    shots = []
    for idx, (start, end) in enumerate(segments, start=1):
        target = round(end - start, 2)
        frames = wan_frame_count(target, fps=16, pad_frames=args.pad_frames)
        shots.append(
            {
                "id": f"shot_{idx:02d}",
                "start_sec": start,
                "end_sec": end,
                "target_sec": target,
                "wan_frames": frames,
                "generated_sec": round(frames / 16.0, 2),
                "transition_out": "cut",
                "audio_cue": "",
                "visual_intent": "",
                "energy": "medium",
                "first_frame_prompt": "",
                "motion_prompt": "",
            }
        )

    payload = {
        "project": args.audio.stem,
        "audio_file": args.audio.name,
        "total_audio_sec": round(total, 2),
        "aspect_ratio": args.aspect,
        "resolution": res_map[args.aspect],
        "native_fps": 16,
        "shots": shots,
    }

    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {len(shots)} shots ({total:.2f}s total) to {args.output}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
