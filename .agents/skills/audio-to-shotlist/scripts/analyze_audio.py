#!/usr/bin/env python3
"""Analyze an audio file using ffmpeg/ffprobe and emit a Wan 2.1/2.2 shotlist draft.

Supports speech pause detection (with optional highpass rumble cleanup),
fixed-beat pacing for continuous music tracks, and exact 4n + 1 frame counts
at 16 fps (Wan 2.1, max 81) or 24 fps (Wan 2.2 TI2V-5B, max 121).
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


def detect_silences(
    audio_path: Path,
    noise_db: float,
    min_silence: float,
    highpass_hz: int = 80,
) -> list[tuple[float, float]]:
    filters = []
    if highpass_hz > 0:
        filters.append(f"highpass=f={highpass_hz}")
    filters.append(f"silencedetect=noise={noise_db}dB:d={min_silence}")

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        str(audio_path),
        "-af",
        ",".join(filters),
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        err = result.stderr.strip().splitlines()[-1:] or ["ffmpeg failed"]
        raise RuntimeError(f"ffmpeg silencedetect failed (code {result.returncode}): {err[0]}")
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


def build_segments(
    total: float,
    silences: list[tuple[float, float]],
    min_shot: float,
    max_shot: float,
) -> list[tuple[float, float]]:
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


def build_fixed_beats(total: float, beat_sec: float, max_shot: float) -> list[tuple[float, float]]:
    """Split continuous music/BGM audio into even beat-aligned slots <= max_shot."""
    slot = min(max(beat_sec, 1.0), max_shot)
    parts = max(1, math.ceil(total / slot))
    step = total / parts
    segments: list[tuple[float, float]] = []
    for i in range(parts):
        a = round(i * step, 2)
        b = round(total if i == parts - 1 else (i + 1) * step, 2)
        segments.append((a, b))
    return segments


def default_max_frames(fps: int) -> int:
    """Return safe ~5s max frame count snapped to 4n + 1."""
    if fps <= 16:
        return 81
    if fps == 24:
        return 121
    n = max(4, math.floor((round(5.0 * fps) - 1) / 4))
    return 4 * n + 1


def wan_frame_count(target_sec: float, fps: int = 16, pad_frames: int = 0, max_frames: int = 81) -> int:
    """Round up to the nearest valid Wan 2.1/2.2 frame count (4n + 1)."""
    raw = math.ceil(target_sec * fps) + pad_frames
    n = max(4, math.ceil((raw - 1) / 4))
    frames = 4 * n + 1
    return min(frames, max_frames)


def resolve_res_map() -> dict[str, list[int]]:
    """Return safe dimensions divisible by 32 (required by Wan22ImageToVideoLatent)."""
    return {"9:16": [480, 832], "16:9": [832, 480], "1:1": [640, 640]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze audio and emit a Wan 2.1/2.2 shotlist JSON draft.")
    parser.add_argument("audio", type=Path, help="Input audio file (mp3, wav, m4a, etc.)")
    parser.add_argument(
        "--mode",
        choices=["auto", "silence", "music"],
        default="auto",
        help="Cut strategy: silence (VO pauses), music (even beat grid), or auto fallback (default: auto)",
    )
    parser.add_argument("--fps", type=int, default=16, help="Native model FPS: 16 for Wan 2.1, 24 for Wan 2.2 TI2V-5B (default: 16)")
    parser.add_argument("--max-frames", type=int, default=None, help="Override max 4n+1 frame cap (default: 81 @ 16fps, 121 @ 24fps)")
    parser.add_argument("--noise-db", type=float, default=-32.0, help="Silence threshold in dB (default: -32)")
    parser.add_argument("--min-silence", type=float, default=0.25, help="Minimum silence duration in seconds (default: 0.25)")
    parser.add_argument("--highpass", type=int, default=80, help="Highpass Hz filter before silencedetect (0 to disable)")
    parser.add_argument("--beat-sec", type=float, default=2.5, help="Target clip length in music mode (default: 2.5)")
    parser.add_argument("--min-shot", type=float, default=1.5, help="Minimum shot length before accepting a cut (default: 1.5)")
    parser.add_argument("--max-shot", type=float, default=4.8, help="Maximum shot length before splitting (default: 4.8)")
    parser.add_argument("--pad-frames", type=int, default=4, help="Extra frames buffer for transitions (default: 4)")
    parser.add_argument("--aspect", choices=["9:16", "16:9", "1:1"], default="9:16", help="Target aspect ratio")
    parser.add_argument("--output", type=Path, default=None, help="Output JSON path (stdout if omitted)")
    args = parser.parse_args()

    if args.fps <= 0:
        print("Error: --fps must be > 0.", file=sys.stderr)
        return 1
    if args.min_shot <= 0 or args.max_shot <= 0 or args.beat_sec <= 0:
        print("Error: --min-shot, --max-shot, and --beat-sec must be > 0.", file=sys.stderr)
        return 1
    if args.pad_frames < 0:
        print("Error: --pad-frames must be >= 0.", file=sys.stderr)
        return 1

    max_frames = args.max_frames if args.max_frames is not None else default_max_frames(args.fps)
    if max_frames < 17 or (max_frames - 1) % 4 != 0:
        print(f"Error: --max-frames ({max_frames}) must be >= 17 and satisfy 4n + 1.", file=sys.stderr)
        return 1

    if not args.audio.is_file():
        print(f"Error: file not found: {args.audio}", file=sys.stderr)
        return 1

    res_map = resolve_res_map()
    try:
        total = probe_duration(args.audio)
    except FileNotFoundError:
        print("Error: ffmpeg/ffprobe are required on PATH.", file=sys.stderr)
        return 1
    except (subprocess.CalledProcessError, ValueError) as exc:
        print(f"Error: could not probe audio duration: {exc}", file=sys.stderr)
        return 1

    strategy_used = args.mode
    if args.mode == "music":
        segments = build_fixed_beats(total, args.beat_sec, args.max_shot)
    else:
        try:
            silences = detect_silences(args.audio, args.noise_db, args.min_silence, args.highpass)
        except (FileNotFoundError, RuntimeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.mode == "auto" and total > 6.0 and not silences:
            segments = build_fixed_beats(total, args.beat_sec, args.max_shot)
            strategy_used = "music_fallback"
        else:
            segments = build_segments(total, silences, args.min_shot, args.max_shot)
            strategy_used = "silence"

    shots = []
    clamped_count = 0
    for idx, (start, end) in enumerate(segments, start=1):
        target = round(end - start, 2)
        desired_raw = math.ceil(target * args.fps) + args.pad_frames
        frames = wan_frame_count(target, fps=args.fps, pad_frames=args.pad_frames, max_frames=max_frames)
        shot: dict = {
            "id": f"shot_{idx:02d}",
            "start_sec": start,
            "end_sec": end,
            "target_sec": target,
            "wan_frames": frames,
            "generated_sec": round(frames / float(args.fps), 2),
            "transition_out": "cut",
            "audio_cue": "",
            "visual_intent": "",
            "energy": "medium",
            "first_frame_prompt": "",
            "motion_prompt": "",
        }
        if desired_raw > max_frames:
            shot["pad_clamped"] = True
            clamped_count += 1
        shots.append(shot)

    if clamped_count:
        print(
            f"Warning: {clamped_count} shot(s) hit max_frames={max_frames} @ {args.fps}fps and lost part of --pad-frames={args.pad_frames}.",
            file=sys.stderr,
        )

    sum_target = round(sum(s["target_sec"] for s in shots), 2)
    payload = {
        "project": args.audio.stem,
        "audio_file": args.audio.name,
        "total_audio_sec": round(total, 2),
        "sum_target_sec": sum_target,
        "duration_delta_sec": round(sum_target - round(total, 2), 2),
        "analysis_mode": strategy_used,
        "aspect_ratio": args.aspect,
        "resolution": res_map[args.aspect],
        "native_fps": args.fps,
        "max_frames": max_frames,
        "shots": shots,
    }

    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {len(shots)} shots ({total:.2f}s total, mode={strategy_used}, {args.fps}fps) to {args.output}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
