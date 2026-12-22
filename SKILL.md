---
name: procedural-sound-generation
description: "Synthesise sound effects from code: whooshes, impacts, risers, downlifters, sub drops, chimes and UI sounds, with envelopes, filter sweeps, FM and layering, seeded NumPy renders and matching Web Audio. Use when a video, app or game needs original effects, or synthesis clicks, aliases or sounds thin or flat. Not for placing sounds against picture (cinematic-sound-design), loudness (audio-mastering) or music (music-supervision)."
license: MIT
compatibility: "Scripts need Python 3.10+ with NumPy and SciPy (matplotlib for spectrograms, soundfile for OGG). The Web Audio module needs a browser; its headless check needs Node.js 18+, playwright-core and Chrome or Edge."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: audio
---

# Procedural sound generation

Make sound effects that are original, repeatable and ready to sync: rendered offline in NumPy to WAV with named sync points, or played live with Web Audio. The core principle: a convincing effect is a few layers, each with its own envelope and its own band, with something moving (pitch, cutoff, level or position) for the whole of its life. A single static oscillator always sounds like a test tone.

## Settle first

Inspect the project: sample rate of the video or app, existing audio files and their levels, whether sounds are baked into a render or triggered at run time, and any brand or product sound already in use.

Ask only what changes the result:

1. What does the sound accompany, and which single moment must it hit (contact, cut, pass, end of build)?
2. Where will it be heard: phone speaker, laptop, headphones, cinema? This decides how much of the effect may live below 150 Hz.
3. Baked (WAV), live (Web Audio), or both? Both means one spec and two renderers.

Defaults when nothing is said: 48 kHz, 24-bit WAV, peaks -1 to -3 dBTP for hits, -9 to -25 dBFS for UI, fixed seed.

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Object or camera passing | `whoosh` recipe: distance level, Doppler, band-pass sweep, pan | A volume swell on unfiltered white noise |
| Landing, slam, logo hit | `impact`: click + pitched body + sub + debris + room | One low sine; it vanishes on small speakers |
| Build into a cut | `riser`, placed so `end_s` lands 2 to 4 frames before the hit, leaving silence between | A riser that tails over the hit |
| Release after a hit | `downlifter`, `sub_drop` | Reversing the riser and calling it done |
| Bell, glass, metal accent | `chime` (FM, inharmonic ratio) | Stacked harmonic sines, which read as organ |
| Interface feedback | `templates/ui-sounds.json` via `scripts/uispec.py` and `scripts/webaudio/ui-sounds.mjs` | Long, bright or loud sounds on frequent actions |
| Swept filter | State variable filter (`synth.svf`) | Recomputing a direct form biquad per sample |
| Sharp waveforms | polyBLEP (`synth.osc`) | `np.sign(np.sin(...))`, which aliases badly |
| Real, recognisable sources (voice, rain on a car) | Recorded or licensed material (cinematic-sound-design) | Synthesis as a point of pride |

## Workflow

1. **Name the anchor.** Write down the event, its time in seconds (frame / fps) and the effect's anchor: `hit_s`, `pass_s`, `end_s` or `start_s`. Exit: one number per effect.
2. **Start from a recipe.** `sfx.py list`, then render with a seed. Change one parameter at a time with `--set`. Exit: a WAV and its `.sound.json` sidecar.
3. **Shape by layer.** For each layer state its band, its envelope and what moves. Remove any layer you cannot justify by muting it. Exit: no two layers doing the same job in the same band.
4. **Look at it.** Render a spectrogram and compare with the intention: sweep direction, where the energy peaks, tail length, no pumping in the low end. Exit: anchor line sits on the feature it names.
5. **Check it.** `check_audio.py` on every file. Exit: all PASS.
6. **Make takes** for anything heard more than twice (`--variations 4`). Exit: takes differ audibly but stay in family.
7. **Listen, or say you have not.** A script cannot judge whether a hit feels heavy. Play on the target device and at low volume. If you cannot hear audio, tell the user which files need their ears.
8. **Hand off.** WAVs, sidecars, the command or set file that rebuilds them, and the anchor times. Final loudness belongs to audio-mastering.

## Rules and reasons

- **Integrate frequency into phase** (`synth.cycles`). `sin(2*pi*f(t)*t)` with a changing `f` plays the wrong pitch: the instantaneous frequency is the derivative of the whole argument.
- **Sweep pitch and cutoff exponentially.** Hearing is logarithmic in frequency; a linear sweep races through the low octaves and crawls at the top.
- **Envelope every start and stop.** A step from zero is a click. Use at least 0.3 ms on transients, 2 to 5 ms elsewhere, and end at exact silence.
- **Exponential decays, stated as T60** (time to fall 60 dB): `tau = T60 / 6.91`. Linear decays sound switched off.
- **Give a hit three time scales:** transient under 15 ms, body 0.2 to 0.8 s, tail 0.6 s and longer. The transient carries the sync; the eye judges contact from it.
- **Keep low layers an octave apart, or keep one.** An 86 Hz body over a 43 Hz sub decays smoothly; 58 over 43 beats 15 times a second and pumps by about 14 dB. When a `sub_drop` sits under an `impact`, turn the impact's own sub off (`sub_db=-60`) and start the drop below its body (`start_hz=60`), or the falling tone cancels the body as it crosses it.
- **Keep the sub mono and unreverberated.** Feed the room a high-passed copy, or the low end smears and cancels on playback systems that sum to mono.
- **Saturate at a raised sample rate** (`synth.saturate`). New harmonics above Nyquist fold back as inharmonic tones.
- **FM needs headroom in frequency:** the top component is about `fc + fm * (I + 1)`. Keep it below Nyquist.
- **Peak level is not loudness.** A sub drop and a click at -1 dBTP are not equally loud. Balance by ear and meter in the mix.
- **Seed everything, from the integer stream.** `synth.uniform` converts raw PCG64 output itself, because NumPy does not promise `Generator` method streams across releases.
- **Web Audio: set `.value` as well as scheduling.** An event at `0.055 s` is not on an exact frame in floating point; until the first event a node uses its default (440 Hz, 350 Hz, gain 1). Also snap starts to whole frames: without both, renders here differed grossly from the offline ones.
- **Web Audio: `Q` on lowpass and highpass is in decibels** (Butterworth is -3.01), on bandpass it is linear.
- **Web Audio: an exponential ramp cannot reach or leave zero.** Ramp to gain/1000, then linearly to 0.
- **Browsers need a gesture** before an `AudioContext` will sound. Create or resume it inside the first click. Drop sounds asked for earlier (hover): queued at time 0 they all fire together on that click.

## Failure, cause, fix

| Symptom | Cause | Fix |
|---|---|---|
| Click at start or end | No fade, or a tail cut while still loud | `synth.fade`; lengthen the file or the decay |
| Metallic whistle that moves against the pitch | Aliasing | polyBLEP, oversampled saturation, lower FM index |
| Sweep sounds wrong or overshoots | Phase computed as `f(t) * t` | Integrate with `synth.cycles` |
| Impact disappears on a phone | All energy below 150 Hz | Read `peak_above_500hz_dbfs` in the sidecar; more than 15 dB under the true peak is weak. Raise `body_start_hz`, `click_db`, `debris_db` |
| Low end pumps or throbs | Two low layers less than an octave apart | `body_end_hz` at least twice `sub_hz`, or one sub |
| Whoosh rumbles, thin on small speakers | Level spent below 100 Hz | Raise `floor_hz` (default 90) |
| Whoosh feels static | Only level changes | Widen `low_hz` to `high_hz`, raise `speed`, keep the pan |
| Riser masks the hit | No gap, riser too loud at the end | 2 to 4 frames of silence; riser 6 dB or more under the hit |
| Same effect sounds machine-like | One take repeated | `--variations`, or `take` in the set file |
| Silent in the browser | Context suspended, or interrupted by a call or screen lock | Call `play()` from a click; `resume()` when the state is not `running` |

## Acceptance criteria

- True peak at or below -1 dBTP; DC at or below -60 dBFS; first and last samples below -54 dBFS.
- Last 5 ms below -40 dBFS, except a riser that stops dead by design.
- Stereo loses no more than 4.5 dB when summed to mono.
- Anchor within one video frame of the feature it names; triggered sounds start within 10 ms of the file start (`--max-onset-ms 10`).
- UI: hover under 40 ms, press under 80 ms, confirmations under 800 ms; frequent actions quieter than rare ones.
- The same command and seed reproduce the file.
- Someone has listened on the target device, or the report says nobody has.

## Scripts

```bash
python "${CLAUDE_SKILL_DIR}/scripts/sfx.py" list
python "${CLAUDE_SKILL_DIR}/scripts/sfx.py" render impact --seed 5 --set body_start_hz=300 --out sfx
python "${CLAUDE_SKILL_DIR}/scripts/sfx.py" render whoosh --variations 4 --out sfx
python "${CLAUDE_SKILL_DIR}/scripts/sfx.py" set "${CLAUDE_SKILL_DIR}/templates/sound-set.json" --out sfx
python "${CLAUDE_SKILL_DIR}/scripts/uispec.py" "${CLAUDE_SKILL_DIR}/templates/ui-sounds.json" --out ui
python "${CLAUDE_SKILL_DIR}/scripts/check_audio.py" sfx ui
python "${CLAUDE_SKILL_DIR}/scripts/spectrogram.py" sfx/impact.wav sfx/whoosh_01.wav --out sheet.png
python "${CLAUDE_SKILL_DIR}/scripts/synth.py" --aliasing 2489
```

`scripts/synth.py` is also the library: oscillators, noise colours, envelopes, cookbook and state variable filters, FM, saturation, pan, synthetic room, mixing, measurement and WAV writing. `scripts/webaudio/ui-sounds.mjs` plays the UI spec live. `scripts/make_previews.py` regenerates the repository's samples and images. `scripts/validate.py` checks the skill's structure.

In a project, copy the script or module you need into the project's tooling rather than importing from the skill folder.

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | You need a formula or number: envelopes, noise, filters, FM, Doppler, levels |
| `references/workflows.md` | Building a particular effect or a UI family step by step |
| `references/advanced-techniques.md` | An effect is correct but unconvincing; layering, aliasing, variation, parity |
| `references/compatibility.md` | Choosing versions or platforms, or asking what was actually run |
| `references/troubleshooting.md` | Something clicks, aliases, differs between renderers or will not play |
| `references/quality-control.md` | Signing off a sound set |
| `references/sources.md` | Checking where a claim comes from |
| `examples/basic/README.md` | A first effect from primitives |
| `examples/intermediate/README.md` | UI sounds in both renderers, a demo page, parity check |
| `examples/advanced/README.md` | A layered reveal hit placed on picture frames, with stems |
| `templates/sound-set.json` | Declaring a batch of effects |
| `templates/ui-sounds.json` | Declaring interface sounds |

## Related skills

- cinematic-sound-design: spotting, placing and layering effects against picture, ambience, licensed libraries.
- audio-mastering: integrated loudness, limiting, delivery targets for the final mix.
- music-supervision: choosing and clearing music.
- audio-reactive-animation: driving visuals from a signal.
- ui-motion-design and cinematic-logo-reveals: the picture these sounds accompany.

If a neighbour is not installed, say where this skill stops, give the basic step (for placement: align the anchor to the frame; for loudness: leave peaks at -1 dBTP or lower) and carry on.
