#!/usr/bin/env python3
"""Deterministic final-render QA gate using ffmpeg/ffprobe.

Checks container/codec specs, black frames, frozen spans, dead silence,
integrated loudness (-14 +/- 0.5 LUFS) and true peak (<= -1.0 dBTP with 0.05 dB slack),
and optionally builds a 4x3 (12-moment) visual contact sheet JPEG.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def probe_media(path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration,size:stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,sample_rate,channels",
        "-of",
        "json",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def detect_video_anomalies(path: Path, black_dur: float = 0.25, freeze_dur: float = 1.5) -> dict:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        str(path),
        "-vf",
        f"blackdetect=d={black_dur}:pix_th=0.08,freezedetect=n=-60dB:d={freeze_dur}",
        "-an",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        err = res.stderr.strip().splitlines()[-1:] or ["ffmpeg video anomaly scan failed"]
        raise RuntimeError(f"ffmpeg failed (code {res.returncode}): {err[0]}")
    blacks = re.findall(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)", res.stderr)
    freezes = re.findall(r"freeze_start:\s*([0-9.]+)", res.stderr)
    return {
        "black_segments": [[float(a), float(b)] for a, b in blacks],
        "freeze_starts": [float(x) for x in freezes],
    }


def detect_audio_metrics(path: Path, target_lufs: float, max_tp: float) -> dict:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        str(path),
        "-vn",
        "-af",
        "silencedetect=noise=-50dB:d=1.0,ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        err = res.stderr.strip().splitlines()[-1:] or ["ffmpeg audio scan failed"]
        raise RuntimeError(f"ffmpeg failed (code {res.returncode}): {err[0]}")
    silences = re.findall(r"silence_start:\s*([0-9.]+)", res.stderr)
    m_i = re.findall(r"I:\s*(-?[0-9.]+)\s*LUFS", res.stderr)
    m_tp = re.findall(r"Peak:\s*(-?[0-9.]+)\s*dBFS", res.stderr)
    lufs = float(m_i[-1]) if m_i else None
    tp = float(m_tp[-1]) if m_tp else None

    lufs_ok = lufs is not None and abs(lufs - target_lufs) <= 0.5
    tp_ok = tp is not None and tp <= (max_tp + 0.05)  # 0.05 dB encoder slack
    return {
        "integrated_lufs": lufs,
        "true_peak_db": tp,
        "target_lufs": target_lufs,
        "max_true_peak_db": max_tp,
        "lufs_ok": lufs_ok,
        "true_peak_ok": tp_ok,
        "long_silence_starts": [float(x) for x in silences],
    }


def build_contact_sheet(path: Path, duration: float, out_jpg: Path, cols: int = 4, rows: int = 3) -> bool:
    count = cols * rows
    # Slightly undersample so all `count` tiles populate cleanly before EOF.
    fps = max((count - 0.15) / max(duration, 0.5), 0.1)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    vf = f"fps={fps:.4f},scale=360:-2,tile={cols}x{rows}:margin=4:padding=4"
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(path),
        "-vf",
        vf,
        "-frames:v",
        "1",
        "-q:v",
        "3",
        str(out_jpg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode == 0 and out_jpg.is_file() and out_jpg.stat().st_size > 0


def summarize_streams(data: dict) -> dict:
    streams = data.get("streams") or []
    fmt = data.get("format") or {}
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {
        "duration_sec": round(float(fmt.get("duration", 0.0)), 2),
        "size_mb": round(int(fmt.get("size", 0)) / (1024 * 1024), 2),
        "video": (
            {
                "codec": v.get("codec_name"),
                "width": v.get("width"),
                "height": v.get("height"),
                "pix_fmt": v.get("pix_fmt"),
                "fps": v.get("r_frame_rate"),
            }
            if v
            else None
        ),
        "audio": (
            {
                "codec": a.get("codec_name"),
                "sample_rate": int(a["sample_rate"]) if a.get("sample_rate") else None,
                "channels": a.get("channels"),
            }
            if a
            else None
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run automated QA checks and contact-sheet export on a rendered MP4.")
    parser.add_argument("video", type=Path, help="Path to rendered MP4 file")
    parser.add_argument("--target-lufs", type=float, default=-14.0, help="Target integrated LUFS (default: -14)")
    parser.add_argument("--max-tp", type=float, default=-1.0, help="Max true peak dBTP (default: -1.0)")
    parser.add_argument("--expected-duration", type=float, default=None, help="Expected total duration (seconds) from shotlist.json")
    parser.add_argument("--duration-tol", type=float, default=0.25, help="Allowed duration delta in seconds (default: 0.25)")
    parser.add_argument("--contact-sheet", type=Path, default=None, help="Optional output JPEG path for 4x3 sheet")
    parser.add_argument("--no-audio", action="store_true", help="Skip audio loudness checks (for silent raw clips)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    if not args.video.is_file():
        print(f"Error: file not found: {args.video}", file=sys.stderr)
        return 1

    try:
        raw_meta = probe_media(args.video)
    except FileNotFoundError:
        print("Error: ffmpeg/ffprobe are required on PATH.", file=sys.stderr)
        return 1
    except (subprocess.CalledProcessError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: failed to probe media: {exc}", file=sys.stderr)
        return 1

    summary = summarize_streams(raw_meta)
    video_qa = None
    audio_qa = None
    issues: list[str] = []

    if args.expected_duration is not None:
        delta = abs(summary["duration_sec"] - args.expected_duration)
        if delta > args.duration_tol:
            issues.append(
                f"Duration {summary['duration_sec']:.2f}s differs from expected {args.expected_duration:.2f}s by {delta:.2f}s (> {args.duration_tol:.2f}s)."
            )

    if summary["video"] is None:
        issues.append("No video stream present.")
    else:
        if summary["video"]["pix_fmt"] != "yuv420p":
            issues.append(f"pix_fmt is {summary['video']['pix_fmt']} (expected yuv420p for broad playback).")
        try:
            video_qa = detect_video_anomalies(args.video)
        except (FileNotFoundError, RuntimeError) as exc:
            issues.append(str(exc))
        else:
            if video_qa["black_segments"]:
                issues.append(f"Detected {len(video_qa['black_segments'])} black segment(s).")
            if video_qa["freeze_starts"]:
                issues.append(f"Detected {len(video_qa['freeze_starts'])} frozen segment(s).")

    if not args.no_audio:
        if summary["audio"] is None:
            issues.append("No audio stream present.")
        else:
            try:
                audio_qa = detect_audio_metrics(args.video, args.target_lufs, args.max_tp)
            except (FileNotFoundError, RuntimeError) as exc:
                issues.append(str(exc))
            else:
                if summary["audio"]["sample_rate"] != 48000:
                    issues.append(f"Audio sample_rate is {summary['audio']['sample_rate']} Hz (expected 48000 Hz).")
                if not audio_qa["lufs_ok"]:
                    issues.append(f"Loudness {audio_qa['integrated_lufs']} LUFS outside {args.target_lufs} +/- 0.5.")
                if not audio_qa["true_peak_ok"]:
                    issues.append(f"True peak {audio_qa['true_peak_db']} dB exceeds {args.max_tp} dBTP (+0.05 slack).")
                if audio_qa["long_silence_starts"]:
                    issues.append(f"Detected {len(audio_qa['long_silence_starts'])} dead-silence span(s) >= 1.0s.")

    sheet_ok = None
    if args.contact_sheet and summary["video"] is not None:
        sheet_ok = build_contact_sheet(args.video, summary["duration_sec"], args.contact_sheet)
        if not sheet_ok:
            issues.append(f"Failed to write contact sheet {args.contact_sheet}.")

    passed = len(issues) == 0
    report = {
        "file": args.video.name,
        "passed": passed,
        "summary": summary,
        "video_qa": video_qa,
        "audio_qa": audio_qa,
        "contact_sheet": str(args.contact_sheet) if sheet_ok else None,
        "issues": issues,
    }

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"[{'PASS' if passed else 'FAIL'}] {args.video.name} ({summary['duration_sec']}s, {summary['size_mb']} MB)")
        for iss in issues:
            print(f"  - {iss}")
        if sheet_ok:
            print(f"  - Contact sheet saved: {args.contact_sheet}")

    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
