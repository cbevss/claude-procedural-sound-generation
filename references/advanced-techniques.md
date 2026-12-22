# Advanced techniques

## Layer by job, not by number

Give each layer one job and one region: transient (2 kHz up, under 15 ms), body (80 to 500 Hz), sub (30 to 60 Hz, at most half the body's final pitch), texture (500 Hz to 8 kHz), air (above 6 kHz), space. Two layers in the same region with the same envelope only add level. Test by muting each: if the effect is not worse, delete it.

## Sync to the transient

- Put the sharpest transient at sample 0 of a hit and place the file by its anchor, not by its visual waveform bulk.
- A body with a 1 ms attack and a click with 0.3 ms read as one event; a sub with 4 to 15 ms attack stays out of the click's way.
- Short layers placed late by 10 to 20 ms thicken a hit; past about 40 ms they are heard as a second event.

## Contrast

A hit is judged against what precedes it. Remove energy before it (gap, dipped music, a riser that stops dead) before adding any to it. The reveal example measures silence in the 120 ms gap.

## Variation without drift

Repeated identical sounds are heard as a machine. Move only parameters that change identity slightly: pitch by a few per cent, filter targets by 10 to 15 per cent, duration under 10 per cent. Keep envelope shapes fixed. Whoosh takes vary in duration, so the anchor moves with them: place each take by its own sidecar. `sfx.py` does this with `--variations`; take 0 is always the unmodified recipe, so adding takes never changes the file already approved.

## Seeds that survive upgrades

- One master seed per effect; one named stream per layer, so adding a layer does not change the noise in the others.
- Convert the raw PCG64 integers to floats yourself. NumPy documents a stream guarantee for the bit generator and none for `Generator` method outputs across releases.
- Filtering and FFTs can differ in the last bits between platforms and library builds. Compare renders with a tolerance, not by file hash, across machines.

## Beyond two-sample polyBLEP

Measured for a 2489 Hz sawtooth: naive -11.7 dB, polyBLEP -27.1 dB, polyBLEP rendered at 192 kHz and decimated with `resample_poly` -32.6 dB. When a bright sustained tone still whistles:

1. Low-pass it; most effects do not need content above 12 kHz from an oscillator.
2. Or build it additively from the harmonics below Nyquist (exact, slower, fine for short sounds).
3. Or render at 4x and decimate, which also covers FM and any distortion in the chain.

Sweeps and short transients hide aliasing; held tones expose it.

## Small speakers

The ear can infer a missing fundamental from its harmonics. `saturate` adds odd harmonics: for a sine at drive 1.8 the third, fifth and seventh sit about 16, 30 and 44 dB below the fundamental; at drive 4 about 11, 19 and 26 dB. This only helps where the harmonics themselves are reproducible: the third harmonic of 31 Hz is 93 Hz. For phones, add a layer at 2 or 4 times the pitch.

## Space

- `synth.room` makes a decorrelated stereo tail: exponential decay to -60 dB at `rt60`, band-limited, after a predelay. It is a plate-like wash, not a model of a real room; it has no early reflections.
- Predelay of 10 to 25 ms keeps the transient dry and legible.
- Send a high-passed copy (200 Hz) and keep the dry sub mono.
- For a specific space, convolve with a measured impulse response whose licence you have checked.

## One spec, two renderers

The UI family renders in NumPy and in Web Audio with a largest sample difference below -100 dB relative to peak (headless Chrome, this machine). What it takes:

1. Restrict the spec to what both implement identically: sine oscillators, a shared integer noise generator (xorshift32 in both languages), cookbook biquads with Web Audio's Q convention.
2. Reproduce automation maths exactly: linear ramp, exponential ramp `v0 (v1/v0) ** ((t-t0)/(t1-t0))`, linear release.
3. Set each `AudioParam.value` as well as scheduling it.
4. Place starts on whole frames, a millionth of a frame early, so floating point cannot push a start to the next frame.
5. A swept filter must update coefficients every sample on both sides.

Square, saw and triangle are left out on purpose: the built-in Web Audio types are band-limited and normalised by the browser and will not match polyBLEP sample for sample.

## Live playback in a product

- Create one context and reuse it; create nodes per sound and disconnect them in `onended`.
- Schedule against `ctx.currentTime`, never with `setTimeout`, for anything rhythmic.
- Change master gain with `setTargetAtTime` to avoid zipper clicks.
- Do not put a `DynamicsCompressorNode` on the output as a safety limiter without listening: it applies its own makeup gain.
