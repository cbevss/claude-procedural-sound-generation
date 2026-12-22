#!/usr/bin/env python3
"""Regenerate the committed sound samples and preview images from the recipes.

    python scripts/make_previews.py            # writes assets/samples and assets/previews

Needs matplotlib for the images and soundfile for the OGG samples.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import runpy
import sys
import tempfile
from pathlib import Path

import sfx
import spectrogram
import synth
import uispec

np = synth.np
ROOT = Path(__file__).resolve().parent.parent
SET = ROOT / "templates" / "sound-set.json"
UI = ROOT / "templates" / "ui-sounds.json"
SAMPLES = ("whoosh_fast", "impact_tight", "riser_3s", "sub_drop", "chime_reveal")


def write_ogg(path: Path, audio, sr: int) -> None:
    try:
        import soundfile
    except ImportError:
        raise SystemExit("soundfile is required for OGG samples: python -m pip install soundfile")
    # Vorbis overshoots the source peaks, so leave room.
    soundfile.write(path, audio * synth.db_to_lin(-1.0), sr, format="OGG", subtype="VORBIS")


def aliasing_figure(out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f0, sr = 2489.0, synth.SR
    n = synth.samples(1.0, sr)
    fig, axes = plt.subplots(2, 1, figsize=(9.6, 4.6), dpi=100, sharex=True)
    window = np.blackman(n)
    for ax, limited, label in zip(axes, (False, True), ("naive sawtooth", "polyBLEP sawtooth")):
        x = synth.osc("saw", f0, n, sr, bandlimit=limited)
        level = 20 * np.log10(np.abs(np.fft.rfft(x * window)) * 2 / window.sum() + 1e-9)
        ax.plot(np.fft.rfftfreq(n, 1 / sr) / 1000, level, linewidth=0.7, color="#2563a8")
        harmonics = np.arange(1, int((sr / 2) // f0) + 1)
        ax.plot(harmonics * f0 / 1000, 20 * np.log10(2 / (np.pi * harmonics)), "o", mfc="none",
                color="#c2410c", label="ideal harmonics")
        ax.set_ylim(-100, 5)
        ax.set_xlim(0, sr / 2000)
        ax.set_ylabel("dB")
        ax.set_title(f"{label}, {f0:g} Hz at 48 kHz: inharmonic energy "
                     f"{synth.alias_db(x, f0, sr):.1f} dB relative to the harmonics", fontsize=9, loc="left")
    axes[0].legend(loc="upper right", fontsize=8)
    axes[1].set_xlabel("kHz")
    fig.tight_layout()
    fig.savefig(out, metadata={"Software": None})
    plt.close(fig)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Regenerate assets/samples and assets/previews.")
    parser.add_argument("--assets", default=str(ROOT / "assets"), help="assets folder to write into")
    args = parser.parse_args(argv)
    previews, samples = Path(args.assets) / "previews", Path(args.assets) / "samples"
    previews.mkdir(parents=True, exist_ok=True)
    samples.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        files, measured = {}, {}
        for entry in sfx.load_set(SET)["sounds"]:
            seed = entry.get("seed", 1)
            audio, anchors, params = sfx.render(entry["recipe"], entry.get("params"), seed,
                                                peak_dbtp=entry.get("peak_dbtp"), take=entry.get("take", 0))
            record = sfx.write(work, entry["id"], entry["recipe"], audio, anchors, params, seed, 0)
            files[entry["id"]] = work / record["file"]
            measured[entry["id"]] = {"anchors": anchors, **record["measured"]}
            if entry["id"] in SAMPLES:
                write_ogg(samples / f"{entry['id']}.ogg", audio, synth.SR)
        spectrogram.draw([files[k] for k in ("whoosh_fast", "whoosh_heavy", "impact_deep", "impact_tight")],
                         previews / "effects-hits.png")
        spectrogram.draw([files[k] for k in ("riser_3s", "downlifter_2s", "sub_drop", "chime_reveal")],
                         previews / "effects-motion.png")

        spec = uispec.load(UI)
        ui_files = []
        for name in spec["sounds"]:
            audio = uispec.render(spec, name)
            ui_files.append(synth.write_wav(samples / f"ui_{name}.wav", audio, spec["sample_rate"], 16))
        spectrogram.draw(ui_files, previews / "ui-sounds.png", columns=3, window=512, fmin=100.0, marks=False)

        reveal = runpy.run_path(str(ROOT / "examples" / "advanced" / "build_reveal.py"))
        with contextlib.redirect_stdout(io.StringIO()):
            reveal["main"](["--out", str(work / "reveal")])
        spectrogram.draw([work / "reveal" / "reveal_mix.wav"], previews / "reveal-hit.png", columns=1)

    aliasing_figure(previews / "aliasing.png")
    (samples / "measurements.json").write_text(json.dumps(measured, indent=2) + "\n", encoding="utf-8")
    total = sum(p.stat().st_size for p in (*previews.iterdir(), *samples.iterdir()))
    print(f"wrote previews and samples ({total / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
