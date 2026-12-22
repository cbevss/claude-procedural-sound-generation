#!/usr/bin/env python3
"""Draw waveform and spectrogram sheets of audio files (needs matplotlib).

    python spectrogram.py fx/whoosh.wav fx/impact.wav --out sheet.png --columns 2
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import synth

np = synth.np


def spectrogram_db(mono: np.ndarray, sr: int, window: int = 2048, hop: int = 256):
    """(times, frequencies, level in dB). A full-scale steady sine reads about 0 dB."""
    from scipy.signal import ShortTimeFFT
    from scipy.signal.windows import hann
    window = min(window, max(64, 2 ** int(math.log2(max(len(mono), 64)))))
    win = hann(window, sym=False)
    transform = ShortTimeFFT(win, hop=min(hop, window // 4), fs=sr)
    padded = np.pad(mono, (0, max(0, window - len(mono))))
    values = np.abs(transform.stft(padded)) * 2.0 / win.sum()
    t = transform.t(len(padded))
    keep = (t >= 0) & (t <= len(mono) / sr)
    return t[keep], transform.f, 20.0 * np.log10(values[:, keep] + 1e-10)


def draw(files, out, columns: int = 2, floor_db: float = -90.0, fmin: float = 30.0,
         fmax: float = 20000.0, window: int = 2048, titles=None, marks=True, dpi: int = 100):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        raise SystemExit("matplotlib is required for spectrograms: python -m pip install matplotlib")
    files = [Path(f) for f in files]
    columns = max(1, min(columns, len(files)))
    rows = math.ceil(len(files) / columns)
    style = {"text.color": "#e8ecf4", "axes.labelcolor": "#aab3c5", "xtick.color": "#aab3c5",
             "ytick.color": "#aab3c5", "font.size": 8}
    with matplotlib.rc_context(style):
        return _sheet(matplotlib, plt, files, Path(out), columns, rows, floor_db, fmin, fmax,
                      window, titles, marks, dpi)


def _sheet(matplotlib, plt, files, out, columns, rows, floor_db, fmin, fmax, window, titles, marks, dpi):
    fig = plt.figure(figsize=(9.6 if columns == 1 else min(9.6, 4.8 * columns), 2.9 * rows), dpi=dpi, facecolor="#10131a")
    cells = fig.add_gridspec(rows, columns, hspace=0.24, wspace=0.16, left=0.08, right=0.985,
                             top=1 - 0.3 / (2.9 * rows), bottom=0.3 / (2.9 * rows))
    for index, path in enumerate(files):
        audio, sr = synth.read_audio(path)
        mono = audio.mean(axis=1) if audio.ndim == 2 else audio
        row, col = divmod(index, columns)
        pair = cells[row, col].subgridspec(2, 1, height_ratios=[1, 2.6], hspace=0.12)
        wave_ax = fig.add_subplot(pair[0])
        spec_ax = fig.add_subplot(pair[1], sharex=wave_ax)
        t = synth.times(len(mono), sr)
        wave_ax.plot(t, mono, color="#6fd3ff", linewidth=0.5)
        wave_ax.set_ylim(-1, 1)
        wave_ax.set_yticks([-1, 0, 1])
        wave_ax.tick_params(labelbottom=False)
        wave_ax.set_facecolor("#171b25")
        title = titles[index] if titles else f"{path.stem}  {len(mono) / sr:.3f} s"
        wave_ax.set_title(title, fontsize=9, loc="left")
        times, freqs, level = spectrogram_db(mono, sr, window)
        band = freqs >= max(0.0, fmin - sr / window)
        spec_ax.pcolormesh(times, freqs[band], np.clip(level[band], floor_db, 0.0), vmin=floor_db, vmax=0.0,
                           cmap="magma", shading="nearest", rasterized=True)
        spec_ax.set_facecolor("#000004")
        spec_ax.set_yscale("log")
        spec_ax.set_ylim(fmin, min(fmax, sr / 2))
        spec_ax.set_yticks([f for f in (50, 100, 500, 1000, 5000, 10000) if fmin <= f <= sr / 2])
        spec_ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda f, _: f"{f / 1000:g}k" if f >= 1000 else f"{f:g}"))
        spec_ax.set_xlim(0, len(mono) / sr)
        spec_ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5 if columns > 2 else 7))
        if col == 0:
            spec_ax.set_ylabel("Hz")
        sidecar = path.with_suffix(".sound.json")
        if marks and sidecar.is_file():
            for key, value in json.loads(sidecar.read_text(encoding="utf-8")).get("anchors", {}).items():
                for axis in (wave_ax, spec_ax):
                    axis.axvline(value, color="#8dff9a", linewidth=1.0, linestyle="--")
                late = value > 0.8 * len(mono) / sr
                wave_ax.text(value, 0.62, f" {key} ", color="#8dff9a", fontsize=7, ha="right" if late else "left")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=fig.get_facecolor(), metadata={"Software": None})
    plt.close(fig)
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Draw waveform and log-frequency spectrogram sheets.")
    parser.add_argument("files", nargs="+", help="audio files; anchors are read from .sound.json sidecars")
    parser.add_argument("--out", default="spectrograms.png")
    parser.add_argument("--columns", type=int, default=2)
    parser.add_argument("--floor", type=float, default=-90.0, help="darkest level in dB (default -90)")
    parser.add_argument("--fmin", type=float, default=30.0)
    parser.add_argument("--fmax", type=float, default=20000.0)
    parser.add_argument("--window", type=int, default=2048, help="FFT size: larger resolves pitch, smaller time")
    args = parser.parse_args(argv)
    try:
        print(draw(args.files, args.out, args.columns, args.floor, args.fmin, args.fmax, args.window))
    except (OSError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
