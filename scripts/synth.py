#!/usr/bin/env python3
"""Offline synthesis primitives for sound effects (NumPy and SciPy).

Import it as a library. Run it directly to measure oscillator aliasing:

    python synth.py --aliasing 2489.0 --wave saw

Conventions: float64 samples, full scale is 1.0, mono arrays are (n,), stereo
arrays are (n, 2), times are in seconds, frequencies in hertz.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import wave as wavelib
import zlib
from pathlib import Path

try:
    import numpy as np
    from scipy import signal
except ImportError as missing:  # pragma: no cover - environment problem
    sys.exit(f"{missing.name} is required: python -m pip install numpy scipy")

SR = 48000


# ----------------------------------------------------------------- units

def db_to_lin(db):
    return 10.0 ** (np.asarray(db, dtype=float) / 20.0)


def lin_to_db(value, floor=-200.0):
    value = float(abs(value))
    return floor if value <= 10 ** (floor / 20) else 20.0 * math.log10(value)


def samples(seconds: float, sr: int = SR) -> int:
    return int(round(seconds * sr))


def times(n: int, sr: int = SR) -> np.ndarray:
    return np.arange(n) / sr


# ----------------------------------------------------------------- randomness

def uniform(n: int, seed: int, name: str = "") -> np.ndarray:
    """n values in [0, 1) from the raw PCG64 integer stream.

    NumPy guarantees the PCG64 integer stream for a seed, but not the streams of
    Generator methods across releases, so the float conversion is done here.
    `name` gives each layer its own stream from one master seed.
    """
    bit_gen = np.random.PCG64([int(seed), zlib.crc32(name.encode("utf-8"))])
    return (bit_gen.random_raw(n) >> np.uint64(11)).astype(np.float64) * 2.0 ** -53


NOISE_BETA = {"white": 0.0, "pink": 1.0, "brown": 2.0, "blue": -1.0, "violet": -2.0}


def noise(n: int, colour: str = "white", seed: int = 0, name: str = "noise",
          sr: int = SR, rms: float = 0.25, low_cut: float = 20.0) -> np.ndarray:
    """Noise whose power spectral density follows f**-beta above `low_cut`.

    white 0 dB/octave, pink -3.01, brown -6.02, blue +3.01, violet +6.02.
    """
    if colour not in NOISE_BETA:
        raise ValueError(f"unknown noise colour {colour!r}; use one of {sorted(NOISE_BETA)}")
    if n <= 0:
        return np.zeros(0)
    size = max(n, 1024)
    spectrum = np.fft.rfft(uniform(size, seed, name) * 2.0 - 1.0)
    freqs = np.fft.rfftfreq(size, 1.0 / sr)
    shape = np.zeros_like(freqs)
    keep = freqs >= low_cut
    shape[keep] = (freqs[keep] / 1000.0) ** (-NOISE_BETA[colour] / 2.0)
    out = np.fft.irfft(spectrum * shape, size)[:n]
    level = math.sqrt(float(np.mean(out ** 2)))
    return out * (rms / level) if level > 0 else out


# ----------------------------------------------------------------- curves and oscillators

def glide(start_hz: float, end_hz: float, n: int, shape: str = "exp",
          sr: int = SR, tau: float = 0.03) -> np.ndarray:
    """A frequency curve.

    exp: constant octaves per second from start to end over n samples.
    lin: constant hertz per second.
    drop: end + (start - end) * exp(-t / tau), the pitch envelope of a struck body.
    """
    x = np.linspace(0.0, 1.0, n)
    if shape == "exp":
        return start_hz * (end_hz / start_hz) ** x
    if shape == "lin":
        return start_hz + (end_hz - start_hz) * x
    if shape == "drop":
        return end_hz + (start_hz - end_hz) * np.exp(-times(n, sr) / tau)
    raise ValueError(f"unknown glide shape {shape!r}; use exp, lin or drop")


def cycles(freq, n: int, sr: int = SR, start: float = 0.0) -> np.ndarray:
    """Accumulated phase in cycles for a constant or per-sample frequency.

    Integrating the frequency is what keeps a sweep correct. sin(2*pi*f(t)*t)
    with a changing f(t) plays the wrong pitch.
    """
    step = np.broadcast_to(np.asarray(freq, dtype=float), (n,)) / sr
    total = np.empty(n)
    if n:
        total[0] = start
        total[1:] = start + np.cumsum(step[:-1])
    return total


def _poly_blep(t: np.ndarray, dt: np.ndarray) -> np.ndarray:
    """Two-sample polynomial correction for a step of height 2 at phase 0."""
    out = np.zeros_like(t)
    after = t < dt
    x = t[after] / dt[after]
    out[after] = x + x - x * x - 1.0
    before = t > 1.0 - dt
    x = (t[before] - 1.0) / dt[before]
    out[before] = x * x + x + x + 1.0
    return out


def _poly_blamp(t: np.ndarray, dt: np.ndarray) -> np.ndarray:
    """Integrated correction for a corner at phase 0: (1 - |x|)**3 / 6, x in samples."""
    distance = np.minimum(t, 1.0 - t) / dt
    return np.where(distance < 1.0, (1.0 - distance) ** 3 / 6.0, 0.0)


def osc(wave: str, freq, n: int, sr: int = SR, phase: float = 0.0,
        bandlimit: bool = True) -> np.ndarray:
    """sine, saw, square or triangle. polyBLEP/polyBLAMP unless bandlimit=False."""
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,))
    total = cycles(f, n, sr, phase)
    if wave == "sine":
        return np.sin(2.0 * np.pi * total)
    t = np.mod(total, 1.0)
    dt = np.clip(np.abs(f) / sr, 1e-9, 0.5)
    if wave == "saw":
        out = 2.0 * t - 1.0
        return out - _poly_blep(t, dt) if bandlimit else out
    if wave == "square":
        out = np.where(t < 0.5, 1.0, -1.0)
        if bandlimit:
            out = out + _poly_blep(t, dt) - _poly_blep(np.mod(t + 0.5, 1.0), dt)
        return out
    if wave == "triangle":
        out = 1.0 - 4.0 * np.abs(t - 0.5)
        if bandlimit:
            out = out + 8.0 * dt * (_poly_blamp(t, dt) - _poly_blamp(np.mod(t + 0.5, 1.0), dt))
        return out
    raise ValueError(f"unknown wave {wave!r}; use sine, saw, square or triangle")


def fm(carrier, modulator, index, n: int, sr: int = SR) -> np.ndarray:
    """Two-operator FM in its phase-modulation form: sin(wc t + I(t) sin(wm t)).

    Components sit at fc + k*fm with amplitude J_k(I).
    """
    wc = 2.0 * np.pi * cycles(carrier, n, sr)
    wm = 2.0 * np.pi * cycles(modulator, n, sr)
    return np.sin(wc + np.broadcast_to(np.asarray(index, dtype=float), (n,)) * np.sin(wm))


def fm_top_frequency(carrier: float, modulator: float, index: float) -> float:
    """Highest significant component by Carson's rule, B = 2 * fm * (I + 1)."""
    return carrier + modulator * (index + 1.0)


# ----------------------------------------------------------------- envelopes

def decay_tau(t60: float) -> float:
    """Time constant of an exponential that falls 60 dB in t60 seconds."""
    return t60 / math.log(1000.0)


def perc(n: int, attack: float, t60: float, sr: int = SR) -> np.ndarray:
    """Linear attack, then exponential decay reaching -60 dB after t60 seconds."""
    t = times(n, sr)
    rise = np.clip(t / attack, 0.0, 1.0) if attack > 0 else np.ones(n)
    return rise * np.exp(-np.maximum(t - attack, 0.0) / decay_tau(t60))


def adsr(n: int, attack: float, decay: float, sustain: float, release: float,
         sr: int = SR) -> np.ndarray:
    """Gate is open for n samples minus the release. Decay and release are exponential.

    `decay` and `release` are the times to cover 60 dB of the remaining distance.
    """
    t = times(n, sr)
    gate_off = max(n / sr - release, 0.0)

    def held(at):
        at = np.asarray(at, dtype=float)
        rise = np.clip(at / attack, 0.0, 1.0) if attack > 0 else np.ones_like(at)
        fall = sustain + (1.0 - sustain) * np.exp(-np.maximum(at - attack, 0.0) / decay_tau(max(decay, 1e-4)))
        return np.where(at < attack, rise, fall)

    level = float(held(gate_off))
    released = level * np.exp(-np.maximum(t - gate_off, 0.0) / decay_tau(max(release, 1e-4)))
    out = np.where(t < gate_off, held(t), released)
    return fade(out, sr, 0.0, min(0.005, release)) if release > 0 else out


def fade(x: np.ndarray, sr: int = SR, fade_in: float = 0.0005, fade_out: float = 0.005) -> np.ndarray:
    """Raised-cosine fades so that no file starts or ends on a step."""
    out = np.array(x, dtype=float, copy=True)
    for length, tail in ((samples(fade_in, sr), False), (samples(fade_out, sr), True)):
        length = min(length, len(out))
        if length < 2:
            continue
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, length))
        if out.ndim == 2:
            ramp = ramp[:, None]
        if tail:
            out[-length:] *= ramp[::-1]
        else:
            out[:length] *= ramp
    return out


# ----------------------------------------------------------------- filters

def biquad(kind: str, f0: float, q: float = math.sqrt(0.5), gain_db: float = 0.0,
           sr: int = SR, web_audio: bool = False) -> np.ndarray:
    """One second-order section from the Audio EQ Cookbook, ready for sosfilt.

    With web_audio=True the coefficients are those of BiquadFilterNode, where the
    Q of lowpass and highpass is a resonance in decibels and shelves use S = 1.
    bandpass is the constant 0 dB peak gain form in both.
    """
    if not 0.0 < f0 < sr / 2:
        raise ValueError(f"cutoff {f0} Hz must be between 0 and Nyquist ({sr / 2} Hz)")
    w0 = 2.0 * math.pi * f0 / sr
    cw, sw = math.cos(w0), math.sin(w0)
    big_a = 10.0 ** (gain_db / 40.0)
    if web_audio and kind in ("lowpass", "highpass"):
        alpha = sw / (2.0 * 10.0 ** (q / 20.0))
    else:
        alpha = sw / (2.0 * q)
    if kind == "lowpass":
        b = ((1 - cw) / 2, 1 - cw, (1 - cw) / 2)
        a = (1 + alpha, -2 * cw, 1 - alpha)
    elif kind == "highpass":
        b = ((1 + cw) / 2, -(1 + cw), (1 + cw) / 2)
        a = (1 + alpha, -2 * cw, 1 - alpha)
    elif kind == "bandpass":
        b = (alpha, 0.0, -alpha)
        a = (1 + alpha, -2 * cw, 1 - alpha)
    elif kind == "notch":
        b = (1.0, -2 * cw, 1.0)
        a = (1 + alpha, -2 * cw, 1 - alpha)
    elif kind == "allpass":
        b = (1 - alpha, -2 * cw, 1 + alpha)
        a = (1 + alpha, -2 * cw, 1 - alpha)
    elif kind == "peaking":
        b = (1 + alpha * big_a, -2 * cw, 1 - alpha * big_a)
        a = (1 + alpha / big_a, -2 * cw, 1 - alpha / big_a)
    elif kind in ("lowshelf", "highshelf"):
        alpha = sw / 2.0 * math.sqrt(2.0)  # shelf slope S = 1
        root = 2.0 * math.sqrt(big_a) * alpha
        s = 1.0 if kind == "lowshelf" else -1.0
        b = (big_a * ((big_a + 1) - s * (big_a - 1) * cw + root),
             s * 2 * big_a * ((big_a - 1) - s * (big_a + 1) * cw),
             big_a * ((big_a + 1) - s * (big_a - 1) * cw - root))
        a = ((big_a + 1) + s * (big_a - 1) * cw + root,
             -s * 2 * ((big_a - 1) + s * (big_a + 1) * cw),
             (big_a + 1) + s * (big_a - 1) * cw - root)
    else:
        raise ValueError(f"unknown filter type {kind!r}")
    return np.array([[b[0] / a[0], b[1] / a[0], b[2] / a[0], 1.0, a[1] / a[0], a[2] / a[0]]])


def filt(x: np.ndarray, kind: str, f0: float, q: float = math.sqrt(0.5),
         gain_db: float = 0.0, sr: int = SR, web_audio: bool = False) -> np.ndarray:
    return signal.sosfilt(biquad(kind, f0, q, gain_db, sr, web_audio), x, axis=0)


def svf(x: np.ndarray, cutoff, q: float = math.sqrt(0.5), mode: str = "low",
        sr: int = SR) -> np.ndarray:
    """State variable filter for swept cutoffs (Simper's trapezoidal form).

    Stays stable when the cutoff moves every sample, where recomputing a direct
    form biquad per sample can click or blow up. mode: low, band, high.
    The band output is scaled by 1/Q so that its peak gain is 0 dB.
    """
    if mode not in ("low", "band", "high"):
        raise ValueError(f"unknown mode {mode!r}; use low, band or high")
    n = len(x)
    fc = np.clip(np.broadcast_to(np.asarray(cutoff, dtype=float), (n,)), 5.0, 0.49 * sr)
    g_all = np.tan(np.pi * fc / sr).tolist()
    k = 1.0 / q
    out = [0.0] * n
    ic1 = ic2 = 0.0
    for i, (v0, g) in enumerate(zip(np.asarray(x, dtype=float).tolist(), g_all)):
        a1 = 1.0 / (1.0 + g * (g + k))
        a2 = g * a1
        a3 = g * a2
        v3 = v0 - ic2
        v1 = a1 * ic1 + a2 * v3
        v2 = ic2 + a2 * ic1 + a3 * v3
        ic1 = 2.0 * v1 - ic1
        ic2 = 2.0 * v2 - ic2
        if mode == "low":
            out[i] = v2
        elif mode == "band":
            out[i] = k * v1
        else:
            out[i] = v0 - k * v1 - v2
    return np.array(out)


# ----------------------------------------------------------------- shaping, space, mixing

def saturate(x: np.ndarray, drive: float = 2.0, oversample: int = 4) -> np.ndarray:
    """tanh saturation at a raised sample rate, so the new harmonics alias less.

    Unity peak in gives unity peak out.
    """
    if drive <= 0:
        return np.array(x, dtype=float, copy=True)
    up = signal.resample_poly(x, oversample, 1, axis=0)
    shaped = np.tanh(drive * up) / math.tanh(drive)
    return signal.resample_poly(shaped, 1, oversample, axis=0)[: len(x)]


def pan(x: np.ndarray, position) -> np.ndarray:
    """Equal-power pan. position -1 is left, 0 centre, +1 right (scalar or curve)."""
    angle = (np.clip(np.broadcast_to(np.asarray(position, dtype=float), (len(x),)), -1, 1) + 1.0) * np.pi / 4.0
    return np.stack((x * np.cos(angle), x * np.sin(angle)), axis=1)


def stereo(x: np.ndarray) -> np.ndarray:
    return x if x.ndim == 2 else np.stack((x, x), axis=1)


def room(rt60: float, seed: int = 0, sr: int = SR, predelay: float = 0.012,
         low_cut: float = 150.0, high_cut: float = 6000.0) -> np.ndarray:
    """A synthetic stereo impulse response: decorrelated noise with an exponential decay."""
    n = samples(rt60, sr)
    envelope = np.exp(-times(n, sr) / decay_tau(rt60))
    sides = []
    for side in ("left", "right"):
        tail = noise(n, "white", seed, f"room-{side}", sr) * envelope
        tail = filt(filt(tail, "highpass", low_cut, sr=sr), "lowpass", high_cut, sr=sr)
        tail = fade(tail, sr, 0.004, 0.02)
        tail /= math.sqrt(float(np.sum(tail ** 2))) or 1.0
        sides.append(np.concatenate((np.zeros(samples(predelay, sr)), tail)))
    return np.stack(sides, axis=1)


def reverb(x: np.ndarray, impulse: np.ndarray, wet_db: float = -12.0) -> np.ndarray:
    """Dry plus convolved signal, stereo, long enough to hold the whole tail."""
    dry = stereo(x)
    wet = np.stack([signal.fftconvolve(dry[:, ch], impulse[:, ch]) for ch in (0, 1)], axis=1)
    out = wet * db_to_lin(wet_db)
    out[: len(dry)] += dry
    return out


def mix(layers, length: int | None = None, sr: int = SR) -> np.ndarray:
    """layers: iterable of (signal, start seconds, gain dB). Returns mono or stereo.

    A layer with a negative start loses its head, so fade it in yourself if it is loud there.
    """
    layers = list(layers)
    two = any(sig.ndim == 2 for sig, _, _ in layers)
    end = max(samples(start, sr) + len(sig) for sig, start, _ in layers)
    n = length if length is not None else end
    out = np.zeros((n, 2) if two else n)
    for sig, start, gain_db in layers:
        sig = stereo(sig) if two else sig
        at = samples(start, sr)
        if at < 0:
            sig, at = sig[-at:], 0
        take = max(0, min(len(sig), n - at))
        out[at:at + take] += sig[:take] * db_to_lin(gain_db)
    return out


# ----------------------------------------------------------------- measurement

def true_peak_db(x: np.ndarray, oversample: int = 4) -> float:
    """Peak of the 4x oversampled signal, an estimate of the BS.1770 true peak."""
    if not len(x):
        return -200.0
    return lin_to_db(np.max(np.abs(signal.resample_poly(x, oversample, 1, axis=0))))


def normalise(x: np.ndarray, peak_dbtp: float = -1.0) -> np.ndarray:
    current = true_peak_db(x)
    return x if current <= -199.0 else x * db_to_lin(peak_dbtp - current)


def measure(x: np.ndarray, sr: int = SR) -> dict:
    """Level, timing and spectrum figures used by the recipes and the checker."""
    mono = x.mean(axis=1) if x.ndim == 2 else x
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    over = np.flatnonzero(np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x))
    loud = np.flatnonzero((np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)) >= peak * 0.01)
    power = np.abs(np.fft.rfft(mono)) ** 2
    freqs = np.fft.rfftfreq(len(mono), 1.0 / sr)
    total = float(power.sum()) or 1.0

    def share(low, high):
        return round(10.0 * math.log10(float(power[(freqs >= low) & (freqs < high)].sum()) / total + 1e-12), 2)

    tail = x[-samples(0.005, sr):]
    small = filt(filt(x, "highpass", 500.0, sr=sr), "highpass", 500.0, sr=sr)  # roughly what a phone keeps
    edge = max(float(np.max(np.abs(x[0]))), float(np.max(np.abs(x[-1])))) if len(x) else 0.0
    out = {
        "duration_s": round(len(x) / sr, 4),
        "channels": 1 if x.ndim == 1 else x.shape[1],
        "sample_peak_dbfs": round(lin_to_db(peak), 2),
        "true_peak_dbtp": round(true_peak_db(x), 2),
        "peak_above_500hz_dbfs": round(lin_to_db(np.max(np.abs(small))), 2),
        "rms_dbfs": round(lin_to_db(math.sqrt(float(np.mean(x ** 2)))), 2),
        "dc_dbfs": round(lin_to_db(np.max(np.abs(np.mean(x, axis=0)))), 2),
        "edge_dbfs": round(lin_to_db(edge), 2),
        "tail_peak_dbfs": round(lin_to_db(np.max(np.abs(tail))), 2),
        "onset_ms": round(1000.0 * (loud[0] if len(loud) and len(over) else 0) / sr, 2),
        "peak_time_s": round(float(np.argmax(np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x))) / sr, 4),
        "centroid_hz": round(float((freqs * power).sum() / total), 1),
        "below_100hz_db": share(0, 100),
        "100_500hz_db": share(100, 500),
        "500_4000hz_db": share(500, 4000),
        "above_4000hz_db": share(4000, sr),
    }
    if x.ndim == 2:
        two = float(np.mean(x ** 2))
        one = float(np.mean(mono ** 2))
        out["mono_fold_db"] = round(10.0 * math.log10(one / two + 1e-12), 2) if two else 0.0
    return out


def alias_db(x: np.ndarray, f0: float, sr: int = SR, width: int = 8) -> float:
    """Energy that is not at a harmonic of f0, relative to the energy that is.

    For steady periodic test tones only.
    """
    n = len(x)
    power = np.abs(np.fft.rfft(x * np.blackman(n))) ** 2
    harmonic = np.zeros(len(power), dtype=bool)
    harmonic[: width + 1] = True  # DC window leakage is not aliasing
    for k in range(1, int((sr / 2) // f0) + 1):
        centre = int(round(k * f0 * n / sr))
        harmonic[max(0, centre - width): centre + width + 1] = True
    return 10.0 * math.log10(float(power[~harmonic].sum()) / float(power[harmonic].sum()) + 1e-20)


# ----------------------------------------------------------------- files

def write_wav(path, x: np.ndarray, sr: int = SR, bits: int = 24, seed: int = 0) -> Path:
    """PCM WAV with TPDF dither of one least significant bit. Refuses to clip."""
    if bits not in (16, 24):
        raise ValueError("bits must be 16 or 24")
    data = np.atleast_2d(np.asarray(x, dtype=float).T).T
    if not np.all(np.isfinite(data)):
        raise ValueError("signal contains NaN or infinity (check for an unstable filter)")
    full = 2 ** (bits - 1)
    flat = data.reshape(-1)
    dither = uniform(len(flat), seed, "dither-a") - uniform(len(flat), seed, "dither-b")
    values = np.round(flat * (full - 1) + dither)
    if len(values) and (values.max() > full - 1 or values.min() < -full):
        raise ValueError(f"signal peaks at {lin_to_db(np.max(np.abs(flat))):.2f} dBFS and would clip; normalise it first")
    ints = values.astype("<i4")
    raw = ints.astype("<i2").tobytes() if bits == 16 else ints.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wavelib.open(str(path), "wb") as handle:
        handle.setnchannels(data.shape[1])
        handle.setsampwidth(bits // 8)
        handle.setframerate(sr)
        handle.writeframes(raw)
    return path


def read_audio(path) -> tuple[np.ndarray, int]:
    """Read WAV (SciPy) or anything libsndfile reads (soundfile, if installed)."""
    path = Path(path)
    if path.suffix.lower() == ".wav":
        from scipy.io import wavfile
        sr, data = wavfile.read(path)
        if data.dtype.kind == "i":
            data = data / float(2 ** (8 * data.dtype.itemsize - 1))
        elif data.dtype.kind == "u":
            data = (data.astype(float) - 128.0) / 128.0
        return np.asarray(data, dtype=float), sr
    try:
        import soundfile
    except ImportError:
        raise SystemExit(f"{path.name}: install soundfile to read non-WAV files (python -m pip install soundfile)")
    data, sr = soundfile.read(path, dtype="float64")
    return data, sr


# ----------------------------------------------------------------- command line

def aliasing_report(f0: float, wave: str, sr: int = SR, seconds: float = 1.0) -> dict:
    n = samples(seconds, sr)
    return {
        "wave": wave, "f0_hz": f0, "sample_rate": sr,
        "naive_alias_db": round(alias_db(osc(wave, f0, n, sr, bandlimit=False), f0, sr), 1),
        "bandlimited_alias_db": round(alias_db(osc(wave, f0, n, sr), f0, sr), 1),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Measure oscillator aliasing (naive against polyBLEP/polyBLAMP).")
    parser.add_argument("--aliasing", type=float, metavar="HZ", default=2489.0, help="test frequency (default 2489)")
    parser.add_argument("--wave", choices=("saw", "square", "triangle"), action="append", help="repeatable; default all")
    parser.add_argument("--rate", type=int, default=SR, help="sample rate")
    args = parser.parse_args(argv)
    if not 0 < args.aliasing < args.rate / 4:
        parser.error("--aliasing must be above 0 and below a quarter of the sample rate")
    waves = args.wave or ["saw", "square", "triangle"]
    print(json.dumps([aliasing_report(args.aliasing, w, args.rate) for w in waves], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
