# Fundamentals

## Contents

- Units and timing
- Oscillators and aliasing
- Noise colours
- Envelopes
- Filters
- FM
- Pitch envelopes and sweeps
- Motion: distance, Doppler, pan
- Levels

## Units and timing

| Quantity | Relation |
|---|---|
| Level | `dB = 20 log10(amplitude)`; -6.02 dB halves amplitude |
| Samples | `n = round(seconds * 48000)`; 1 ms = 48 samples |
| Video frame at 25 fps | 40 ms = 1920 samples |
| Video frame at 30000/1001 fps | 33.37 ms = 1601.6 samples: compute each event from its frame number, never by adding rounded frames |
| Semitones | `ratio = 2 ** (semitones / 12)`; cents: `2 ** (cents / 1200)` |

48 kHz is the sample rate to use for anything going into video.

## Oscillators and aliasing

A sampled signal holds frequencies up to half the sample rate (24 kHz). Anything generated above that folds back to `|f - k * sr|`, at pitches unrelated to the note. A naive sawtooth at 2489 Hz has harmonics far past 24 kHz, and its folded energy here measured only 11.7 dB below the wanted harmonics.

polyBLEP replaces the two samples around each jump with a polynomial that approximates a band-limited step. With `t` the phase in [0, 1) and `dt = f / sr`:

```text
if t < dt:        x = t / dt;          correction = 2x - x*x - 1
elif t > 1 - dt:  x = (t - 1) / dt;    correction = x*x + 2x + 1
saw = (2t - 1) - correction
```

A triangle has corners, not jumps, so it takes the integrated form (polyBLAMP): `(1 - |x|)**3 / 6` for `|x| < 1` samples from the corner, scaled by the change of slope per sample (`8 * dt`), added at the lower corner and subtracted at the upper.

Measured with `synth.py --aliasing`, inharmonic energy relative to harmonic energy over 0 to 24 kHz:

| Wave | 997 Hz naive / corrected | 2489 Hz naive / corrected |
|---|---|---|
| saw | -15.9 / -32.4 dB | -11.7 / -27.1 dB |
| square | -17.7 / -33.6 dB | -13.8 / -30.8 dB |
| triangle | -49.3 / -61.6 dB | -37.9 / -51.5 dB |

Much of what remains is high in the band. See `advanced-techniques.md` for going further.

## Noise colours

Power spectral density proportional to `f ** -beta`:

| Colour | beta | Slope per octave | Typical use |
|---|---|---|---|
| white | 0 | 0 dB | clicks, hiss, the start of a riser |
| pink | 1 | -3.01 dB | air, whooshes, debris; equal energy per octave |
| brown | 2 | -6.02 dB | rumble, weight |
| blue | -1 | +3.01 dB | sparkle |
| violet | -2 | +6.02 dB | very thin fizz; dither-like |

`synth.noise` shapes white noise in the frequency domain, removes everything below 20 Hz and scales to a set RMS. The slopes above are asserted by the tests to within 0.15 dB per octave.

## Envelopes

- ADSR: linear attack, then decay towards the sustain level, hold while the gate is open, release.
- Percussive (AD): attack then exponential decay. Most effects use this.
- Exponential decay `e(t) = exp(-t / tau)` falls 8.69 dB per time constant; `tau = T60 / ln(1000) = T60 / 6.91`.

| Job | Attack | T60 |
|---|---|---|
| Click transient | 0.3 ms | 5 to 15 ms |
| UI press | 0.5 to 2 ms | 25 to 60 ms |
| Impact body | 1 ms | 0.25 to 0.6 s |
| Sub | 4 to 15 ms | 1 to 2.5 s |
| Bell | 2 ms | 1.5 to 4 s |

These are starting points chosen for this library, not standards.

## Filters

Biquads follow the Audio EQ Cookbook: `w0 = 2 pi f0 / sr`, `alpha = sin(w0) / (2 Q)`, and for low-pass `b = ((1-cos w0)/2, 1-cos w0, (1-cos w0)/2)`, `a = (1+alpha, -2 cos w0, 1-alpha)`. `Q = 0.7071` is Butterworth (flat, -3.01 dB at `f0`). `synth.biquad` returns a second-order section for `scipy.signal.sosfilt`.

Web Audio's `BiquadFilterNode` uses the same forms with one difference: for `lowpass` and `highpass`, `alpha = sin(w0) / (2 * 10 ** (Q / 20))`, so Q is the gain at `f0` in decibels. For `bandpass`, `notch`, `allpass` and `peaking` Q is linear. Its shelves fix the slope `S = 1`. `detune` shifts the frequency by `2 ** (detune / 1200)`.

For moving cutoffs use the state variable filter (`synth.svf`):

```text
g = tan(pi * fc / sr);  k = 1 / Q
a1 = 1 / (1 + g (g + k));  a2 = g a1;  a3 = g a2
v3 = x - ic2
v1 = a1 ic1 + a2 v3          (band)
v2 = ic2 + a2 ic1 + a3 v3    (low)
ic1 = 2 v1 - ic1;  ic2 = 2 v2 - ic2
high = x - k v1 - v2
```

With a fixed cutoff it matches the cookbook filter of the same type and Q to rounding error (tested). The library scales the band output by `k` so its peak is 0 dB.

## FM

`y = sin(2 pi fc t + I sin(2 pi fm t))`. Components sit at `fc + k fm` for all integers k, with amplitude `J_k(I)`, the Bessel function of the first kind; negative frequencies reflect with inverted sign. The tests check the amplitudes against `scipy.special.jv`.

- Integer `fm / fc` ratios give harmonic (pitched) spectra; ratios such as 1.4 give inharmonic, metallic or bell spectra.
- Bandwidth is about `2 fm (I + 1)`.
- Make `I` follow the amplitude envelope: bright at the strike, pure as it dies. This is Chowning's bell, drum and wood-drum method.

| Sound in Chowning (1973) | fc | fm | I | Duration |
|---|---|---|---|---|
| Bell | 200 Hz | 280 Hz | 10 falling to 0 | 15 s |
| Drum | 200 Hz | 280 Hz | 2 | 0.2 s |
| Wood drum | 80 Hz | 55 Hz | 25, falling fast | 0.2 s |

## Pitch envelopes and sweeps

- Struck body: `f(t) = f_end + (f_start - f_end) exp(-t / tau)`, `tau` 20 to 40 ms. The fall reads as a mass being hit; a longer tau reads as a cartoon.
- Sweeps: `f(t) = f0 (f1 / f0) ** (t / T)`, constant octaves per second.
- Always accumulate phase: `phase[n] = phase[n-1] + f[n-1] / sr`.

## Motion: distance, Doppler, pan

For a source passing at speed `v`, closest distance `d` at time `t0`:

```text
x = v (t - t0)          r = sqrt(d*d + x*x)
level ~ (d / r) ** focus
radial velocity (positive receding) = v x / r
frequency factor = c / (c + radial),  c = 343 m/s
pan position ~ x / r
```

At 25 m/s the factor runs from about +1.31 semitones approaching to -1.22 receding; at 45 m/s from +2.43 to -2.13. Point-source pressure falls as `1/r` (focus 1); the recipe uses 1.5 to make the pass more pointed, which is a design choice, not physics.

Equal-power pan: `L = cos(a)`, `R = sin(a)`, `a = (p + 1) pi / 4` for position `p` in [-1, 1].

## Levels

| Measure | Meaning here |
|---|---|
| Sample peak | Largest sample |
| True peak | Peak of the 4x oversampled signal, an estimate of the ITU-R BS.1770 method |
| RMS | Average power; a rough guide to density, not loudness |
| DC | Mean value; wastes headroom and clicks at edits |

Integrated loudness is defined for programmes, not for half-second effects, and is left to the mix (audio-mastering).
