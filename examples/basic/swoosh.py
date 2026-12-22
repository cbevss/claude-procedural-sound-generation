#!/usr/bin/env python3
"""The smallest useful effect: a transition swoosh from noise, a swept filter and an envelope.

    python swoosh.py --out out
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import synth  # noqa: E402

np = synth.np


def swoosh(duration: float = 0.45, seed: int = 4, sr: int = synth.SR):
    n = synth.samples(duration, sr)
    x = np.linspace(0.0, 1.0, n)
    arc = np.sin(np.pi * x ** 0.8)                       # rises, peaks just before the middle, falls
    cutoff = 300.0 * (4000.0 / 300.0) ** arc             # the sweep is exponential: octaves, not hertz
    air = synth.svf(synth.noise(n, "pink", seed, "air", sr), cutoff, q=1.8, mode="band", sr=sr)
    shaped = synth.fade(air * arc ** 2, sr, 0.005, 0.02)
    return synth.normalise(synth.pan(shaped, 1.2 * x - 0.6), -6.0)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Render a short transition swoosh.")
    parser.add_argument("--out", default="out")
    parser.add_argument("--duration", type=float, default=0.45)
    parser.add_argument("--seed", type=int, default=4)
    args = parser.parse_args(argv)
    audio = swoosh(args.duration, args.seed)
    path = synth.write_wav(Path(args.out) / "swoosh.wav", audio, seed=args.seed)
    m = synth.measure(audio)
    print(f"{path.name}: {m['duration_s']} s, {m['true_peak_dbtp']} dBTP, peak at {m['peak_time_s']} s, "
          f"mono fold {m['mono_fold_db']} dB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
