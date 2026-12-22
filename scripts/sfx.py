#!/usr/bin/env python3
"""Seeded sound effect recipes: whoosh, impact, riser, downlifter, sub drop, FM chime.

    python sfx.py list
    python sfx.py render whoosh --seed 7 --set peak_at=0.6 --out fx
    python sfx.py render impact --variations 4 --out fx
    python sfx.py set ../templates/sound-set.json --out fx

Each WAV gets a <name>.sound.json sidecar with the parameters, the sync anchors
(seconds from the start of the file) and the measured levels.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import synth

np = synth.np
SPEED_OF_SOUND = 343.0  # m/s in dry air near 20 C


def _n(seconds, sr):
    n = synth.samples(seconds, sr)
    if n < 2:
        raise ValueError("duration is too short")
    return n


def whoosh(p: dict, seed: int, sr: int):
    """A source passing the listener: Doppler, distance level, air filtering and pan."""
    n = _n(p["duration"], sr)
    t = synth.times(n, sr)
    t0 = p["peak_at"] * p["duration"]
    along = p["speed"] * (t - t0)                       # metres past the closest point
    distance = np.hypot(p["distance"], along)
    near = p["distance"] / distance                     # 1 at the closest point
    radial = p["speed"] * along / distance              # positive when receding
    doppler = SPEED_OF_SOUND / (SPEED_OF_SOUND + radial)
    level = near ** p["focus"]
    cutoff = p["low_hz"] * (p["high_hz"] / p["low_hz"]) ** near * doppler
    air = synth.svf(synth.noise(n, "pink", seed, "air", sr), cutoff, p["q"], "band", sr)
    hiss = synth.svf(synth.noise(n, "white", seed, "hiss", sr), np.minimum(cutoff * 3.0, 0.45 * sr), 0.8, "high", sr)
    body = synth.svf(synth.noise(n, "brown", seed, "body", sr, low_cut=p["floor_hz"]), cutoff * 0.3, 0.8, "low", sr)
    mono = (air + hiss * synth.db_to_lin(p["hiss_db"]) * near + body * synth.db_to_lin(p["body_db"])) * level
    out = synth.pan(mono, p["direction"] * p["width"] * along / distance)
    out = synth.fade(synth.filt(out, "highpass", p["floor_hz"], sr=sr), sr, 0.03, 0.05)
    return out, {"pass_s": round(t0, 4)}


def impact(p: dict, seed: int, sr: int):
    """Transient click, pitched body, sub and debris tail, then a synthetic room.

    Keep body_end_hz at twice sub_hz or more: closer together the two beat, and the low end pumps.
    """
    n = _n(p["duration"], sr)
    t = synth.times(n, sr)
    click_n = synth.samples(0.012, sr)
    click = synth.noise(click_n, "white", seed, "click", sr) * synth.perc(click_n, 0.0003, 0.010, sr)
    click = synth.filt(click, "highpass", p["click_hz"], sr=sr)

    pitch = synth.glide(p["body_start_hz"], p["body_end_hz"], n, "drop", sr, tau=p["pitch_tau"])
    body = synth.osc("sine", pitch, n, sr) * synth.perc(n, 0.001, p["body_t60"], sr)
    body = synth.saturate(body, p["drive"])

    sub = synth.osc("sine", p["sub_hz"], n, sr) * synth.perc(n, 0.004, p["sub_t60"], sr)

    cutoff = 250.0 + (p["debris_hz"] - 250.0) * np.exp(-t / 0.12)
    debris = synth.svf(synth.noise(n, "pink", seed, "debris", sr), cutoff, 0.7, "low", sr)
    debris *= synth.perc(n, 0.001, p["debris_t60"], sr)

    dry = synth.mix([(click, 0.0, p["click_db"]), (body, 0.0, p["body_db"]),
                     (sub, 0.0, p["sub_db"]), (debris, 0.0, p["debris_db"])], length=n, sr=sr)
    # The room is fed without the low end, which would otherwise smear the sub.
    send = synth.filt(dry, "highpass", 200.0, sr=sr)
    impulse = synth.room(p["room_t60"], seed, sr)
    wet = synth.reverb(send, impulse, p["wet_db"]) - synth.mix([(synth.stereo(send), 0.0, 0.0)],
                                                               length=len(send) + len(impulse) - 1, sr=sr)
    out = synth.mix([(synth.stereo(dry), 0.0, 0.0), (wet, 0.0, 0.0)], length=n, sr=sr)
    out = synth.filt(out, "highpass", 25.0, sr=sr)
    return synth.fade(out, sr, 0.0003, min(0.25, p["duration"] / 4)), {"hit_s": 0.0}


def riser(p: dict, seed: int, sr: int):
    """Noise and detuned saws that climb in pitch, level, brightness and pulse rate, then stop dead."""
    n = _n(p["duration"], sr)
    x = synth.times(n, sr) / p["duration"]
    swell = synth.db_to_lin(-p["range_db"] * (1.0 - x) ** 1.2)

    cutoff = p["noise_start_hz"] * (p["noise_end_hz"] / p["noise_start_hz"]) ** x
    air = np.stack([synth.svf(synth.noise(n, "white", seed, f"air-{side}", sr), cutoff, p["q"], "band", sr)
                    for side in ("left", "right")], axis=1)

    top = p["tone_start_hz"] * 2.0 ** max(p["octaves"], 0.0)
    if top > sr / 8:
        raise ValueError(f"the riser tone reaches {top:.0f} Hz, where the saws alias; keep it below {sr / 8:.0f} Hz")
    pitch = p["tone_start_hz"] * 2.0 ** (p["octaves"] * x ** 1.5)
    tone = np.zeros((n, 2))
    phases = synth.uniform(3, seed, "phases")
    for voice, (cents, position) in enumerate(((-p["detune_cents"], -0.6), (0.0, 0.0), (p["detune_cents"], 0.6))):
        saw = synth.osc("saw", pitch * 2.0 ** (cents / 1200.0), n, sr, phase=float(phases[voice]))
        tone += synth.pan(saw, position) / 3.0
    bright = np.minimum(pitch * (2.0 + 10.0 * x), 0.45 * sr)
    tone = np.stack([synth.svf(tone[:, ch], bright, 0.9, "low", sr) for ch in (0, 1)], axis=1)

    rate = p["pulse_start_hz"] * (p["pulse_end_hz"] / p["pulse_start_hz"]) ** x
    pulse = 1.0 - p["pulse_depth"] * x * (0.5 + 0.5 * np.cos(2.0 * np.pi * synth.cycles(rate, n, sr)))

    out = air * synth.db_to_lin(p["noise_db"]) + tone * synth.db_to_lin(p["tone_db"])
    out *= (swell * pulse)[:, None]
    out = synth.filt(out, "highpass", 60.0, sr=sr)
    return synth.fade(out, sr, 0.05, 0.008), {"end_s": round(n / sr, 4)}


def downlifter(p: dict, seed: int, sr: int):
    """Energy leaving after a hit: a falling noise sweep and a falling tone."""
    n = _n(p["duration"], sr)
    x = synth.times(n, sr) / p["duration"]
    cutoff = p["start_hz"] * (p["end_hz"] / p["start_hz"]) ** x
    air = np.stack([synth.svf(synth.noise(n, "pink", seed, f"air-{side}", sr), cutoff, p["q"], "low", sr)
                    for side in ("left", "right")], axis=1)
    tone = synth.osc("sine", synth.glide(p["tone_start_hz"], p["tone_end_hz"], n, "exp", sr), n, sr)
    out = air + synth.stereo(tone) * synth.db_to_lin(p["tone_db"])
    out *= synth.db_to_lin(-p["range_db"] * x)[:, None]
    out = synth.filt(out, "highpass", 30.0, sr=sr)
    return synth.fade(out, sr, 0.004, p["duration"] * 0.25), {"start_s": 0.0}


def sub_drop(p: dict, seed: int, sr: int):
    """A falling low sine, saturated so that odd harmonics carry the movement on smaller speakers."""
    n = _n(p["duration"], sr)
    t = synth.times(n, sr)
    pitch = synth.glide(p["start_hz"], p["end_hz"], n, "exp", sr)
    tone = synth.osc("sine", pitch, n, sr)
    tone *= np.clip(t / p["attack"], 0, 1) * np.exp(-t / synth.decay_tau(p["t60"]))
    tone = synth.saturate(tone, p["drive"])
    tone = synth.filt(tone, "highpass", 20.0, sr=sr)
    return synth.fade(tone, sr, 0.001, p["duration"] * 0.2), {"start_s": 0.0}


def chime(p: dict, seed: int, sr: int):
    """Chowning's FM bell: inharmonic ratio 1:1.4, index falling with the amplitude."""
    n = _n(p["duration"], sr)
    top = synth.fm_top_frequency(p["pitch_hz"], p["pitch_hz"] * p["ratio"], p["index"])
    if top >= sr / 2:
        raise ValueError(f"FM components reach {top:.0f} Hz, above Nyquist; lower pitch_hz, ratio or index")
    voices = []
    for side, cents in (("left", -p["spread_cents"]), ("right", p["spread_cents"])):
        carrier = p["pitch_hz"] * 2.0 ** (cents / 1200.0)
        env = synth.perc(n, p["attack"], p["t60"], sr)
        voices.append(synth.fm(carrier, carrier * p["ratio"], p["index"] * env, n, sr) * env)
    out = synth.filt(np.stack(voices, axis=1), "highpass", 80.0, sr=sr)
    return synth.fade(out, sr, 0.0005, p["duration"] * 0.2), {"hit_s": 0.0}


RECIPES = {
    "whoosh": (whoosh, -3.0, {
        "duration": 0.9, "peak_at": 0.55, "speed": 25.0, "distance": 2.0, "focus": 1.5, "direction": 1.0,
        "width": 0.85, "low_hz": 250.0, "high_hz": 2600.0, "q": 1.3, "hiss_db": -14.0, "body_db": -8.0,
        "floor_hz": 90.0}),
    "impact": (impact, -1.0, {
        "duration": 2.0, "click_hz": 2500.0, "click_db": -6.0, "body_start_hz": 190.0, "body_end_hz": 86.0,
        "pitch_tau": 0.03, "body_t60": 0.55, "body_db": -3.0, "drive": 2.5, "sub_hz": 43.0, "sub_t60": 1.3,
        "sub_db": -6.0, "debris_hz": 7000.0, "debris_t60": 0.6, "debris_db": -5.0, "room_t60": 1.4, "wet_db": -10.0}),
    "riser": (riser, -3.0, {
        "duration": 3.0, "range_db": 34.0, "noise_start_hz": 300.0, "noise_end_hz": 9000.0, "q": 2.0,
        "tone_start_hz": 110.0, "octaves": 3.0, "detune_cents": 14.0, "noise_db": 0.0, "tone_db": -12.0,
        "pulse_start_hz": 3.0, "pulse_end_hz": 16.0, "pulse_depth": 0.6}),
    "downlifter": (downlifter, -4.0, {
        "duration": 2.0, "start_hz": 9000.0, "end_hz": 150.0, "q": 1.2, "tone_start_hz": 660.0,
        "tone_end_hz": 55.0, "tone_db": -20.0, "range_db": 30.0}),
    "sub_drop": (sub_drop, -2.0, {
        "duration": 1.8, "start_hz": 95.0, "end_hz": 31.0, "attack": 0.012, "t60": 2.4, "drive": 1.8}),
    "chime": (chime, -6.0, {
        "duration": 2.5, "pitch_hz": 523.25, "ratio": 1.4, "index": 5.0, "attack": 0.002, "t60": 2.2,
        "spread_cents": 3.0}),
}

# Parameters moved between takes so repeated uses do not sound identical: (name, fraction either way).
VARY = {
    "whoosh": (("speed", 0.15), ("high_hz", 0.12), ("duration", 0.08)),
    "impact": (("body_start_hz", 0.08), ("sub_hz", 0.04), ("debris_hz", 0.15)),
    "riser": (("noise_end_hz", 0.10), ("detune_cents", 0.2)),
    "downlifter": (("start_hz", 0.10),),
    "sub_drop": (("start_hz", 0.06),),
    "chime": (("index", 0.12),),
}


def parameters(name: str, overrides: dict | None = None) -> dict:
    if name not in RECIPES:
        raise ValueError(f"unknown recipe {name!r}; use one of {', '.join(RECIPES)}")
    params = dict(RECIPES[name][2])
    for key, value in (overrides or {}).items():
        if key not in params:
            raise ValueError(f"{name} has no parameter {key!r}; it has {', '.join(params)}")
        value = float(value)
        if not math.isfinite(value):
            raise ValueError(f"{key} must be a finite number")
        params[key] = value
    return params


def variant(name: str, params: dict, seed: int, take: int) -> dict:
    """Take 0 is the recipe as written; later takes move a few parameters, repeatably."""
    out = dict(params)
    if take:
        moves = synth.uniform(len(VARY[name]), seed, f"vary-{take}") * 2.0 - 1.0
        for (key, amount), move in zip(VARY[name], moves):
            out[key] = round(out[key] * (1.0 + amount * float(move)), 4)
    return out


def render(name: str, params: dict | None = None, seed: int = 1, sr: int = synth.SR,
           peak_dbtp: float | None = None, take: int = 0):
    """Return (audio, anchors, final parameters)."""
    final = variant(name, parameters(name, params), seed, take)
    build, default_peak, _ = RECIPES[name]
    audio, anchors = build(final, seed + take * 1009, sr)
    audio = synth.normalise(audio, default_peak if peak_dbtp is None else peak_dbtp)
    return audio, anchors, final


def write(folder, stem: str, name: str, audio, anchors, params, seed: int, take: int,
          sr: int = synth.SR, bits: int = 24) -> dict:
    path = synth.write_wav(Path(folder) / f"{stem}.wav", audio, sr, bits, seed)
    record = {"file": path.name, "recipe": name, "seed": seed, "take": take, "sample_rate": sr,
              "bit_depth": bits, "anchors": anchors, "params": params, "measured": synth.measure(audio, sr)}
    path.with_suffix(".sound.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def load_set(path) -> dict:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = set()
    if spec.get("version") != 1 or not isinstance(spec.get("sounds"), list) or not spec["sounds"]:
        raise ValueError("a sound set needs version 1 and a non-empty sounds list")
    for entry in spec["sounds"]:
        unknown = set(entry) - {"id", "recipe", "seed", "take", "peak_dbtp", "params", "use"}
        if unknown:
            raise ValueError(f"unknown key(s) in a set entry: {sorted(unknown)}")
        ident = entry.get("id", "")
        if not ident or not all(c.isalnum() or c in "-_" for c in ident) or ident in ids:
            raise ValueError(f"id {ident!r} must be unique and use letters, digits, - or _")
        ids.add(ident)
        parameters(entry.get("recipe"), entry.get("params"))
    return spec


def _report(record: dict) -> None:
    m = record["measured"]
    anchors = " ".join(f"{k}={v}" for k, v in record["anchors"].items())
    print(f"{record['file']:28s} {m['duration_s']:6.3f} s  true peak {m['true_peak_dbtp']:6.2f} dBTP  {anchors}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Render seeded sound effects to WAV with sync anchors.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="show the recipes and their parameters")
    one = sub.add_parser("render", help="render one recipe")
    one.add_argument("recipe", choices=sorted(RECIPES))
    one.add_argument("--seed", type=int, default=1)
    one.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override a parameter")
    one.add_argument("--variations", type=int, default=1, help="number of takes (default 1)")
    one.add_argument("--peak", type=float, help="true-peak target in dBTP (default depends on the recipe)")
    one.add_argument("--name", help="file name without extension (default the recipe name)")
    many = sub.add_parser("set", help="render every entry of a sound set JSON file")
    many.add_argument("spec")
    for command in (one, many):
        command.add_argument("--out", default="sfx", help="output folder (default sfx)")
        command.add_argument("--rate", type=int, default=synth.SR, help="sample rate (default 48000)")
        command.add_argument("--bits", type=int, choices=(16, 24), default=24)
    args = parser.parse_args(argv)

    if args.command == "list":
        print(json.dumps({name: {"about": build.__doc__.strip().splitlines()[0], "peak_dbtp": peak,
                                 "params": params}
                          for name, (build, peak, params) in RECIPES.items()}, indent=2))
        return 0
    if args.rate < 32000:
        parser.error("--rate must be at least 32000 for these recipes")
    try:
        if args.command == "render":
            overrides = dict(item.split("=", 1) for item in args.set if "=" in item)
            if len(overrides) != len(args.set):
                raise ValueError("--set takes KEY=VALUE, once per parameter")
            stem = args.name or args.recipe
            for take in range(max(1, args.variations)):
                audio, anchors, params = render(args.recipe, overrides, args.seed, args.rate, args.peak, take)
                suffix = f"_{take + 1:02d}" if args.variations > 1 else ""
                _report(write(args.out, stem + suffix, args.recipe, audio, anchors, params,
                              args.seed, take, args.rate, args.bits))
        else:
            for entry in load_set(args.spec)["sounds"]:
                seed, take = entry.get("seed", 1), entry.get("take", 0)
                audio, anchors, params = render(entry["recipe"], entry.get("params"), seed, args.rate,
                                                entry.get("peak_dbtp"), take)
                _report(write(args.out, entry["id"], entry["recipe"], audio, anchors, params,
                              seed, take, args.rate, args.bits))
    except (OSError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
