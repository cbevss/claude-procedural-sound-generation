#!/usr/bin/env python3
"""Build a reveal hit for a fictional product from recipes: riser, gap, impact, sub, tail, accent.

    python build_reveal.py --out out

Each layer is placed by its sync anchor on a frame of the picture, and written as a
full-length stem so that an editor can rebalance it. The stems sum to the mix.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))

import sfx  # noqa: E402
import synth  # noqa: E402

np = synth.np


def build(cue: dict, sr: int = synth.SR):
    """Return (mix, stems by name, report)."""
    fps = cue["fps"]
    length = synth.samples(cue["length_frames"] / fps, sr)
    hit = cue["hit_frame"] / fps
    targets = {"hit": hit, "gap": hit - cue["gap_frames"] / fps}
    stems, report = {}, {"hit_s": hit, "gap_s": cue["gap_frames"] / fps, "layers": []}
    for layer in cue["layers"]:
        audio, anchors, _ = sfx.render(layer["recipe"], layer.get("params"), layer["seed"], sr)
        start = targets[layer["at"]] - anchors[layer["anchor"]]
        first = synth.samples(start, sr)
        if first < 0:                       # starts before the picture: trim its head and fade in
            audio = synth.fade(audio[-first:], sr, 0.05, 0.0)
            first = 0
        placed = synth.mix([(synth.stereo(audio), first / sr, layer["gain_db"])], length=length, sr=sr)
        stems[layer["stem"]] = stems.get(layer["stem"], 0) + placed
        report["layers"].append({"stem": layer["stem"], "recipe": layer["recipe"], "start_s": round(first / sr, 4)})
    # A layer cut short by the end of the picture gets a fade, not a step.
    stems = {name: synth.fade(stem, sr, 0.0, 0.25) for name, stem in stems.items()}
    total = sum(stems.values())
    gain = synth.db_to_lin(cue["mix_peak_dbtp"] - synth.true_peak_db(total))
    stems = {name: stem * gain for name, stem in stems.items()}
    total = total * gain

    def level(from_s, to_s):
        part = total[synth.samples(from_s, sr):synth.samples(to_s, sr)]
        return round(synth.lin_to_db(np.sqrt(np.mean(part ** 2))), 1)

    report["rms_before_gap_db"] = level(targets["gap"] - 0.2, targets["gap"])
    report["rms_in_gap_db"] = level(targets["gap"] + 0.01, hit)
    report["rms_after_hit_db"] = level(hit, hit + 0.2)
    report["mix"] = synth.measure(total, sr)
    return total, stems, report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build the layered reveal hit and its stems.")
    parser.add_argument("--cue", default=str(HERE / "reveal-cue.json"))
    parser.add_argument("--out", default="out")
    args = parser.parse_args(argv)
    cue = json.loads(Path(args.cue).read_text(encoding="utf-8"))
    total, stems, report = build(cue)
    out = Path(args.out)
    synth.write_wav(out / "reveal_mix.wav", total)
    for seed, (name, stem) in enumerate(sorted(stems.items()), 1):
        synth.write_wav(out / f"reveal_stem_{name}.wav", stem, seed=seed)
    (out / "reveal.sound.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (out / "reveal_mix.sound.json").write_text(
        json.dumps({"anchors": {"hit_s": report["hit_s"]}}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
