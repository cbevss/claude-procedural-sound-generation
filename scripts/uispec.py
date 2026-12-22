#!/usr/bin/env python3
"""Render the interface sound family in a UI spec to WAV, matching ui-sounds.mjs.

The same JSON drives this offline renderer and the Web Audio one, so the sound a
video is cut with is the sound the product plays.

    python uispec.py ../templates/ui-sounds.json --out ui
    python uispec.py ../templates/ui-sounds.json --validate
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import synth

np = synth.np

FILTERS = ("lowpass", "highpass", "bandpass")
COMMON = {"type", "start", "attack", "decay", "gain"}
KEYS = {
    "tone": COMMON | {"freq", "freq_end", "glide"},
    "noise": COMMON | {"filter", "cutoff", "cutoff_end", "glide", "q", "seed"},
}


def validate(spec: dict) -> list[str]:
    """Every problem in the spec, as messages. An empty list means it is usable."""
    problems = []
    if spec.get("version") != 1:
        problems.append("version must be 1")
    sr = spec.get("sample_rate")
    if not isinstance(sr, int) or sr < 8000:
        problems.append("sample_rate must be an integer of at least 8000")
        sr = synth.SR
    if not isinstance(spec.get("release"), (int, float)) or spec["release"] <= 0:
        problems.append("release must be a positive number of seconds")
    sounds = spec.get("sounds")
    if not isinstance(sounds, dict) or not sounds:
        return problems + ["sounds must be a non-empty object"]
    for name, sound in sounds.items():
        layers = sound.get("layers")
        if not layers:
            problems.append(f"{name}: needs at least one layer")
            continue
        total_gain = 0.0
        for index, layer in enumerate(layers):
            where = f"{name}.layers[{index}]"
            kind = layer.get("type")
            if kind not in KEYS:
                problems.append(f"{where}: type must be tone or noise")
                continue
            for key in sorted(set(layer) - KEYS[kind]):
                problems.append(f"{where}: unknown key {key!r}")
            for key in ("start", "attack", "decay", "gain"):
                if not isinstance(layer.get(key), (int, float)) or layer[key] < 0:
                    problems.append(f"{where}: {key} must be a number of at least 0")
            if not layer.get("attack", 0) > 0 or not layer.get("decay", 0) > 0:
                problems.append(f"{where}: attack and decay must be above 0")
            total_gain += layer.get("gain", 0) or 0
            names = ("freq", "freq_end") if kind == "tone" else ("cutoff", "cutoff_end")
            for key in names:
                if key in layer and not 0 < layer[key] < sr / 2:
                    problems.append(f"{where}: {key} must be between 0 and Nyquist")
            if names[0] not in layer:
                problems.append(f"{where}: missing {names[0]}")
            if names[1] in layer and not layer.get("glide", 0) > 0:
                problems.append(f"{where}: {names[1]} needs glide above 0")
            if kind == "noise":
                if layer.get("filter") not in FILTERS:
                    problems.append(f"{where}: filter must be one of {FILTERS}")
                if not isinstance(layer.get("q"), (int, float)):
                    problems.append(f"{where}: q is required")
                elif layer.get("filter") == "bandpass" and layer["q"] <= 0:
                    problems.append(f"{where}: bandpass q is linear and must be above 0")
                if not isinstance(layer.get("seed"), int) or layer["seed"] < 1:
                    problems.append(f"{where}: seed must be a positive integer")
        if total_gain > 1.0:
            problems.append(f"{name}: layer gains add to {total_gain:.2f}; keep the sum at 1.0 or below")
    return problems


def load(path) -> dict:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        problems = validate(spec)
    except (AttributeError, TypeError) as wrong_type:
        raise ValueError(f"a value has the wrong JSON type ({wrong_type})") from None
    if problems:
        raise ValueError("; ".join(problems))
    return spec


def xorshift32(seed: int, n: int) -> np.ndarray:
    """Marsaglia's 13, 17, 5 generator, identical to the JavaScript renderer. Range [-1, 1)."""
    x = seed & 0xFFFFFFFF or 1
    out = np.empty(n)
    for i in range(n):
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        out[i] = x / 2147483648.0 - 1.0
    return out


def envelope(n: int, layer: dict, release: float, sr: int) -> np.ndarray:
    """setValueAtTime(0), linear ramp to gain, exponential ramp to gain/1000, linear ramp to 0."""
    t = synth.times(n, sr)
    attack, decay, gain = layer["attack"], layer["decay"], layer["gain"]
    env = np.where(t < attack, gain * t / attack, gain * 0.001 ** ((t - attack) / decay))
    after = t - attack - decay
    env = np.where(after >= 0, gain * 0.001 * np.clip(1.0 - after / release, 0.0, 1.0), env)
    return env


def curve(layer: dict, key: str, n: int, sr: int) -> np.ndarray:
    start = layer[key]
    end = layer.get(f"{key}_end")
    if end is None:
        return np.full(n, float(start))
    x = np.clip(synth.times(n, sr) / layer["glide"], 0.0, 1.0)
    return start * (end / start) ** x


def swept_biquad(x: np.ndarray, kind: str, cutoff: np.ndarray, q: float, sr: int) -> np.ndarray:
    """Direct form I with the coefficients recomputed every sample, as an a-rate BiquadFilterNode does."""
    out = np.empty(len(x))
    x1 = x2 = y1 = y2 = 0.0
    for i, x0 in enumerate(x.tolist()):
        b0, b1, b2, _, a1, a2 = synth.biquad(kind, float(cutoff[i]), q, sr=sr, web_audio=True)[0]
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out[i] = y0
        x2, x1, y2, y1 = x1, x0, y1, y0
    return out


def render_layer(layer: dict, release: float, sr: int) -> np.ndarray:
    n = synth.samples(layer["attack"] + layer["decay"] + release, sr)
    if layer["type"] == "tone":
        source = np.sin(2.0 * math.pi * synth.cycles(curve(layer, "freq", n, sr), n, sr))
    else:
        source = xorshift32(layer["seed"], n)
        if "cutoff_end" in layer:
            source = swept_biquad(source, layer["filter"], curve(layer, "cutoff", n, sr), layer["q"], sr)
        else:
            source = synth.filt(source, layer["filter"], layer["cutoff"], layer["q"], sr=sr, web_audio=True)
    return source * envelope(n, layer, release, sr)


def render(spec: dict, name: str) -> np.ndarray:
    if name not in spec["sounds"]:
        raise KeyError(f"no sound {name!r}; the spec has {', '.join(spec['sounds'])}")
    sr = spec["sample_rate"]
    layers = spec["sounds"][name]["layers"]
    return synth.mix([(render_layer(layer, spec["release"], sr), layer["start"], 0.0) for layer in layers], sr=sr)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Render a UI sound spec to WAV files.")
    parser.add_argument("spec", help="JSON file such as templates/ui-sounds.json")
    parser.add_argument("--out", default="ui-sounds", help="output folder (default ui-sounds)")
    parser.add_argument("--only", action="append", help="render only this sound; repeatable")
    parser.add_argument("--bits", type=int, choices=(16, 24), default=24)
    parser.add_argument("--validate", action="store_true", help="check the spec and write nothing")
    args = parser.parse_args(argv)
    try:
        spec = load(args.spec)
    except (OSError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    if args.validate:
        print(f"{args.spec}: {len(spec['sounds'])} sounds, valid")
        return 0
    unknown = [n for n in args.only or [] if n not in spec["sounds"]]
    if unknown:
        parser.error(f"unknown sound(s) {unknown}; the spec has {sorted(spec['sounds'])}")
    for name in args.only or spec["sounds"]:
        audio = render(spec, name)
        path = synth.write_wav(Path(args.out) / f"ui_{name}.wav", audio, spec["sample_rate"], args.bits)
        info = synth.measure(audio, spec["sample_rate"])
        print(f"{path.name:24s} {info['duration_s']:6.3f} s  peak {info['sample_peak_dbfs']:6.2f} dBFS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
