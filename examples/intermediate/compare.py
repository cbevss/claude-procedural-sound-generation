#!/usr/bin/env python3
"""Compare the Web Audio render of a UI spec with the offline NumPy render, sample by sample.

    python compare.py --web out/web
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import synth  # noqa: E402
import uispec  # noqa: E402

np = synth.np


def compare(spec: dict, web_folder: Path) -> list[dict]:
    rows = []
    for name in spec["sounds"]:
        offline = uispec.render(spec, name)
        live, sr = synth.read_audio(web_folder / f"ui_{name}.wav")
        n = max(len(offline), len(live))
        a = np.pad(offline, (0, n - len(offline)))
        b = np.pad(live, (0, n - len(live)))
        peak = float(np.max(np.abs(a)))
        rows.append({
            "sound": name,
            "sample_rate": sr,
            "max_error_db_re_peak": round(synth.lin_to_db(np.max(np.abs(a - b)) / peak), 1),
            "rms_error_db_re_peak": round(synth.lin_to_db(np.sqrt(np.mean((a - b) ** 2)) / peak), 1),
        })
    return rows


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Compare Web Audio and NumPy renders of a UI spec.")
    parser.add_argument("--web", default="out/web", help="folder written by render_offline.mjs")
    parser.add_argument("--spec", default=str(ROOT / "templates" / "ui-sounds.json"))
    parser.add_argument("--limit", type=float, default=-40.0, help="largest allowed error, dB re peak")
    args = parser.parse_args(argv)
    rows = compare(uispec.load(args.spec), Path(args.web))
    print(json.dumps(rows, indent=2))
    worst = max(row["max_error_db_re_peak"] for row in rows)
    print(f"worst sample error {worst} dB re peak (limit {args.limit})", file=sys.stderr)
    return 0 if worst <= args.limit else 1


if __name__ == "__main__":
    sys.exit(main())
