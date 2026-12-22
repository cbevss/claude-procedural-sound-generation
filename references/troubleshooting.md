# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `check_audio.py` reports the first or last sample | No fade, or filter ringing at the edge | Fade after the last filter, not before it |
| "last 5 ms peak ... tail is cut off" | File shorter than the decay | Longer `duration` or shorter T60. A riser is exempt when its sidecar is present; otherwise pass `--max-tail 0` |
| "would clip; normalise it first" | Sum of layers above full scale | `synth.normalise(x, -1)` before writing |
| "contains NaN or infinity" | Unstable filter or divide by zero | Keep cutoff inside (0, Nyquist), Q above 0; prefer `svf` for sweeps |
| Pitch sweep lands on the wrong note | `sin(2 pi f(t) t)` | `synth.cycles` |
| Whistle moving opposite to the sweep | Aliasing | polyBLEP, lower FM index, oversample distortion |
| "FM components reach ... above Nyquist" | `pitch_hz`, `ratio` or `index` too high | Lower one of them |
| Thin or vanishes in mono | Decorrelated or anti-phase stereo | Correlated centre layer; narrower `width` |
| Low end wobbles | Two sub layers at close frequencies beating | One sub layer, or an octave between them: `body_end_hz` at least twice `sub_hz`; with a `sub_drop` under an impact, `sub_db=-60` on the impact and `start_hz=60` on the drop |
| Whoosh has no arc | `speed` low relative to `distance`, or cutoff range narrow | Raise `speed`, lower `distance`, widen `low_hz`/`high_hz` |
| Different noise after a library upgrade | Using `Generator` distributions | Use `synth.uniform` |
| Web render differs from offline render | Parameter left at its default before the first event; start one frame late; Q convention | See "One spec, two renderers" in `advanced-techniques.md` |
| `exponentialRampToValueAtTime` throws or does nothing | Target of 0, or previous value 0 or of opposite sign | Ramp to a small positive value, then linearly to 0 |
| No sound in the browser, no error | Context is `suspended`, or `interrupted` after a call or screen lock | Create or resume inside a click or key handler |
| A burst of sounds on the first click | Sounds requested before any gesture were queued at time 0 | Drop them, as `createUiPlayer` does |
| "the riser tone reaches ... Hz" | `tone_start_hz` or `octaves` too high for the saws | Lower either; the limit is one eighth of the sample rate |
| Page works from a server but not from disk | Module imports and `fetch` are blocked for `file:` pages | Serve the folder: `python -m http.server --bind 127.0.0.1` |
| `matplotlib is required` | Spectrograms need it | `python -m pip install matplotlib` |
| `playwright-core is missing` | Dependencies not installed | `npm install` in `examples/intermediate` |
| Wildcards not expanded on Windows | PowerShell passes `*.wav` literally | `check_audio.py` expands them itself; pass the folder to other tools or list files |
