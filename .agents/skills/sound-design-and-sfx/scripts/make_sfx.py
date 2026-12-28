#!/usr/bin/env python3
"""Generate deterministic, license-free SFX WAV files (48 kHz, 16-bit PCM)
using Python stdlib only, and write sfx-manifest.json with measured peak offsets.

Peak offsets let you align risers, reverse-swooshes, and whooshes so their
loudest moment lands exactly on the visual cut frame.
"""

import argparse
import json
import math
import random
import struct
import sys
import wave
from pathlib import Path

SAMPLE_RATE = 48000
KINDS = (
    "whoosh",
    "reverse-swoosh",
    "riser",
    "bass-hit",
    "thump",
    "shimmer",
    "ambience-wind",
    "ambience-room",
)


def clamp(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def one_pole_lowpass(samples: list[float], cutoff_hz: float) -> list[float]:
    rc = 1.0 / (2.0 * math.pi * max(cutoff_hz, 20.0))
    dt = 1.0 / SAMPLE_RATE
    alpha = dt / (rc + dt)
    out = [0.0] * len(samples)
    prev = 0.0
    for i, x in enumerate(samples):
        prev = prev + alpha * (x - prev)
        out[i] = prev
    return out


def one_pole_bandpass_sweep(samples: list[float], f_start: float, f_end: float) -> list[float]:
    """Simple time-varying lowpass - slower-lowpass sweep for swoosh/riser air."""
    n = len(samples)
    out = [0.0] * n
    lp_fast = 0.0
    lp_slow = 0.0
    dt = 1.0 / SAMPLE_RATE
    for i, x in enumerate(samples):
        t = i / max(1, n - 1)
        freq = f_start * ((f_end / max(f_start, 1.0)) ** t)
        rc_fast = 1.0 / (2.0 * math.pi * max(freq, 40.0))
        rc_slow = 1.0 / (2.0 * math.pi * max(freq * 0.25, 20.0))
        a_fast = dt / (rc_fast + dt)
        a_slow = dt / (rc_slow + dt)
        lp_fast += a_fast * (x - lp_fast)
        lp_slow += a_slow * (x - lp_slow)
        out[i] = lp_fast - lp_slow
    return out


def normalize_and_measure(samples: list[float], peak_db: float = -1.5) -> tuple[list[float], float]:
    max_abs = max((abs(s) for s in samples), default=0.0)
    if max_abs < 1e-9:
        return samples, 0.0
    target_amp = 10.0 ** (peak_db / 20.0)
    scale = target_amp / max_abs
    norm = [clamp(s * scale) for s in samples]

    # Measure peak offset using a 10ms RMS window so brief transients align cleanly.
    win = max(1, int(0.010 * SAMPLE_RATE))
    best_idx = 0
    best_e = -1.0
    energy = sum(s * s for s in norm[:win])
    best_e = energy
    for i in range(win, len(norm)):
        energy += norm[i] * norm[i] - norm[i - win] * norm[i - win]
        if energy > best_e:
            best_e = energy
            best_idx = i - win // 2
    peak_offset_ms = round((best_idx / SAMPLE_RATE) * 1000.0, 1)
    return norm, peak_offset_ms


def render_kind(kind: str, duration: float, seed: int) -> tuple[list[float], float]:
    rng = random.Random(seed)
    n = max(1, int(duration * SAMPLE_RATE))
    samples = [0.0] * n

    if kind == "whoosh":
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        filtered = one_pole_bandpass_sweep(noise, 180.0, 2200.0)
        for i in range(n):
            t = i / max(1, n - 1)
            env = math.sin(math.pi * t) ** 1.6
            samples[i] = filtered[i] * env
        return normalize_and_measure(samples, -2.0)

    if kind == "reverse-swoosh":
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        filtered = one_pole_bandpass_sweep(noise, 150.0, 3200.0)
        for i in range(n):
            t = i / max(1, n - 1)
            env = (t ** 2.6) * (1.0 if t < 0.96 else max(0.0, (1.0 - t) / 0.04))
            samples[i] = filtered[i] * env
        return normalize_and_measure(samples, -2.0)

    if kind == "riser":
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        air = one_pole_bandpass_sweep(noise, 240.0, 4800.0)
        phase = 0.0
        for i in range(n):
            t = i / max(1, n - 1)
            freq = 65.0 * (4.0 ** t)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            tone = 0.55 * math.sin(phase) + 0.25 * math.sin(phase * 1.5)
            env = (t ** 2.0) * (1.0 if t < 0.97 else max(0.0, (1.0 - t) / 0.03))
            samples[i] = (0.45 * tone + 0.65 * air[i]) * env
        return normalize_and_measure(samples, -2.0)

    if kind == "bass-hit":
        phase = 0.0
        fade_out = min(n // 4, int(0.010 * SAMPLE_RATE))
        for i in range(n):
            t = i / SAMPLE_RATE
            freq = 36.0 + 95.0 * math.exp(-t * 14.0)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            env = math.exp(-t * 3.4) * (1.0 - math.exp(-t * 220.0))
            punch = 0.25 * rng.uniform(-1.0, 1.0) * math.exp(-t * 55.0)
            samples[i] = (math.sin(phase) + 0.25 * math.sin(2.0 * phase) + punch) * env
        for i in range(fade_out):
            samples[-1 - i] *= i / max(1, fade_out)
        return normalize_and_measure(samples, -1.5)

    if kind == "thump":
        phase = 0.0
        fade_out = min(n // 4, int(0.010 * SAMPLE_RATE))
        for i in range(n):
            t = i / SAMPLE_RATE
            freq = 48.0 + 82.0 * math.exp(-t * 26.0)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            env = math.exp(-t * 8.5) * (1.0 - math.exp(-t * 350.0))
            samples[i] = math.sin(phase) * env
        for i in range(fade_out):
            samples[-1 - i] *= i / max(1, fade_out)
        return normalize_and_measure(samples, -2.0)

    if kind == "shimmer":
        freqs = (523.25, 659.25, 783.99, 1046.5)  # C major soft chord
        for i in range(n):
            t = i / SAMPLE_RATE
            tn = i / max(1, n - 1)
            env = math.sin(math.pi * tn) ** 1.3
            val = sum(math.sin(2.0 * math.pi * f * t + k * 0.4) * (1.0 + 0.15 * math.sin(2.0 * math.pi * (3.0 + k) * t)) for k, f in enumerate(freqs))
            samples[i] = (val / len(freqs)) * env
        return normalize_and_measure(samples, -6.0)

    if kind == "ambience-wind":
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        low = one_pole_lowpass(noise, 420.0)
        for i in range(n):
            t = i / SAMPLE_RATE
            mod = 0.55 + 0.45 * math.sin(2.0 * math.pi * 0.19 * t) * math.sin(2.0 * math.pi * 0.07 * t + 1.1)
            samples[i] = low[i] * mod
        # Soft loop fade at edges
        fade = min(n // 8, int(0.4 * SAMPLE_RATE))
        for i in range(fade):
            w = i / max(1, fade)
            samples[i] *= w
            samples[-1 - i] *= w
        return normalize_and_measure(samples, -10.0)

    if kind == "ambience-room":
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        low = one_pole_lowpass(noise, 180.0)
        fade = min(n // 10, int(0.25 * SAMPLE_RATE))
        for i in range(fade):
            w = i / max(1, fade)
            low[i] *= w
            low[-1 - i] *= w
        return normalize_and_measure(low, -18.0)

    raise ValueError(f"Unsupported SFX kind: {kind}")


def write_wav_stereo(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            v = int(clamp(s) * 32767.0)
            packed = struct.pack("<hh", v, v)
            frames.extend(packed)
        wf.writeframes(frames)


DEFAULT_DURATIONS = {
    "whoosh": 0.65,
    "reverse-swoosh": 0.85,
    "riser": 1.80,
    "bass-hit": 1.20,
    "thump": 0.45,
    "shimmer": 1.60,
    "ambience-wind": 6.00,
    "ambience-room": 5.00,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize deterministic license-free SFX WAVs + sfx-manifest.json.")
    parser.add_argument(
        "kinds",
        nargs="*",
        default=["whoosh", "riser", "bass-hit", "thump", "ambience-wind"],
        help=f"SFX kinds to generate ({', '.join(KINDS)}, or 'all')",
    )
    parser.add_argument("--out-dir", type=Path, default=Path("sfx"), help="Output directory (default: ./sfx)")
    parser.add_argument("--duration", type=float, default=None, help="Override duration (seconds) when generating 1 kind")
    parser.add_argument("--seed", type=int, default=42, help="Base deterministic seed (default: 42)")
    args = parser.parse_args()

    selected = list(KINDS) if args.kinds == ["all"] else args.kinds
    for k in selected:
        if k not in KINDS:
            print(f"Error: unknown kind '{k}'. Valid: {', '.join(KINDS)}, all", file=sys.stderr)
            return 1

    if args.duration is not None and args.duration <= 0:
        print(f"Error: --duration ({args.duration}) must be > 0.", file=sys.stderr)
        return 1
    if args.duration is not None and len(selected) > 1:
        print("Warning: --duration applies only when generating a single kind; using defaults.", file=sys.stderr)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {}
    for idx, kind in enumerate(selected):
        dur = args.duration if (args.duration is not None and len(selected) == 1) else DEFAULT_DURATIONS[kind]
        samples, peak_offset_ms = render_kind(kind, dur, args.seed + idx * 101)
        out_path = args.out_dir / f"{kind}.wav"
        write_wav_stereo(out_path, samples)
        manifest[kind] = {
            "file": out_path.name,
            "duration_sec": round(dur, 3),
            "sample_rate": SAMPLE_RATE,
            "channels": 2,
            "peak_offset_ms": peak_offset_ms,
            "align_rule": "adelay_ms = max(0, round(cut_time_ms - peak_offset_ms))",
        }
        print(f"[OK] {out_path} ({dur:.2f}s, peak @ {peak_offset_ms:.1f} ms)")

    manifest_path = args.out_dir / "sfx-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] Manifest written to {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
