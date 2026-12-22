#!/usr/bin/env python3
"""Pass or fail checks for sound effect assets before they go to an edit or a build.

    python check_audio.py fx/*.wav
    python check_audio.py fx --max-tp -1 --json report.json

A file whose .sound.json sidecar has an end_s anchor (a riser) is meant to stop dead,
so the tail check is skipped for it.

Exit code 0 when every file passes, 1 when any fails, 2 on unreadable input.
Programme loudness is a mix decision and is not judged here.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import synth

LIMITS = {"max_tp": -1.0, "max_dc": -60.0, "max_edge": -54.0, "max_tail": -40.0,
          "min_fold": -4.5, "rate": 48000, "max_onset_ms": None}


def stops_dead(path: Path) -> bool:
    sidecar = path.with_suffix(".sound.json")
    try:
        return "end_s" in json.loads(sidecar.read_text(encoding="utf-8")).get("anchors", {})
    except (OSError, ValueError):
        return False


def check(audio, sr: int, limits: dict) -> tuple[dict, list[str]]:
    if not len(audio):
        raise ValueError("contains no samples")
    measured = synth.measure(audio, sr)
    fails = []
    if not synth.np.all(synth.np.isfinite(audio)):
        return measured, ["contains NaN or infinite samples"]
    if measured["sample_peak_dbfs"] <= -90:
        fails.append("file is silent")
    if measured["true_peak_dbtp"] > limits["max_tp"] + 0.05:
        fails.append(f"true peak {measured['true_peak_dbtp']} dBTP is above {limits['max_tp']}")
    if measured["dc_dbfs"] > limits["max_dc"]:
        fails.append(f"DC offset {measured['dc_dbfs']} dBFS is above {limits['max_dc']}")
    if measured["edge_dbfs"] > limits["max_edge"]:
        fails.append(f"first or last sample is at {measured['edge_dbfs']} dBFS; add a fade or it clicks")
    if measured["tail_peak_dbfs"] > limits["max_tail"]:
        fails.append(f"last 5 ms peak {measured['tail_peak_dbfs']} dBFS; the tail is cut off")
    if "mono_fold_db" in measured and measured["mono_fold_db"] < limits["min_fold"]:
        fails.append(f"loses {-measured['mono_fold_db']} dB when summed to mono")
    if limits["rate"] and sr != limits["rate"]:
        fails.append(f"sample rate {sr}, expected {limits['rate']}")
    if limits["max_onset_ms"] is not None and measured["onset_ms"] > limits["max_onset_ms"]:
        fails.append(f"sound starts {measured['onset_ms']} ms into the file")
    return measured, fails


def collect(items) -> list[Path]:
    """Files, folders and wildcard patterns (PowerShell does not expand those itself)."""
    found = []
    for item in items:
        if Path(item).is_dir():
            found += sorted(p for p in Path(item).iterdir() if p.suffix.lower() in (".wav", ".ogg", ".flac"))
        else:
            found += [Path(m) for m in sorted(glob.glob(item))] or [Path(item)]
    return found


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check sound effect files against delivery limits.")
    parser.add_argument("files", nargs="+", help="audio files, folders or wildcard patterns")
    parser.add_argument("--max-tp", type=float, default=LIMITS["max_tp"], help="true peak ceiling, dBTP")
    parser.add_argument("--max-tail", type=float, default=LIMITS["max_tail"],
                        help="peak of the last 5 ms, dBFS; raise it for sounds meant to stop dead")
    parser.add_argument("--max-onset-ms", type=float, help="latest allowed start of sound, for triggered effects")
    parser.add_argument("--rate", type=int, default=LIMITS["rate"], help="required sample rate, 0 for any")
    parser.add_argument("--json", help="also write the report to this file")
    args = parser.parse_args(argv)
    limits = dict(LIMITS, max_tp=args.max_tp, max_tail=args.max_tail, rate=args.rate,
                  max_onset_ms=args.max_onset_ms)
    report, failed = [], 0
    files = collect(args.files)
    if not files:
        print("error: no audio files found", file=sys.stderr)
        return 2
    for path in files:
        try:
            audio, sr = synth.read_audio(path)
            measured, fails = check(audio, sr, dict(limits, max_tail=0.0) if stops_dead(path) else limits)
        except (OSError, ValueError, RuntimeError) as problem:
            print(f"error: {path.name}: {problem}", file=sys.stderr)
            return 2
        failed += bool(fails)
        report.append({"file": path.name, "ok": not fails, "failures": fails, "measured": measured})
        print(f"{'PASS' if not fails else 'FAIL'}  {path.name:28s} {measured['true_peak_dbtp']:7.2f} dBTP  "
              f"{measured['duration_s']:6.3f} s  {'; '.join(fails)}")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{len(files) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
