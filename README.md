<p align="center">
  <img src="assets/banner.svg" alt="Procedural Sound Generation: Synthesise whooshes, impacts, risers and UI sounds from code" width="100%">
</p>

# Procedural Sound Generation

> With this skill installed, Claude Code can synthesise original sound effects from code, render them with seeds and sync points, check them, and play the interface ones live in a browser.

[![Validate](https://github.com/cbevss/claude-procedural-sound-generation/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-procedural-sound-generation/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-procedural-sound-generation?sort=semver)](https://github.com/cbevss/claude-procedural-sound-generation/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

A video, game or app often needs a whoosh, a hit or a button sound that nobody else owns and that can be rebuilt with one parameter changed. This skill gives Claude the method (layers, envelopes, sweeps, FM, motion, aliasing, levels) and working code for it, in NumPy for offline renders and in Web Audio for live playback.

![Waveforms and log-frequency spectrograms of two whooshes and two impacts](assets/previews/effects-hits.png)

Two whooshes and two impacts from `templates/sound-set.json`, rendered by `scripts/sfx.py` and drawn by `scripts/make_previews.py` (NumPy 2.5.5, SciPy 1.18.1, matplotlib 3.11.2). Dashed lines are the sync anchors written beside each file.

## What it does

- Renders seeded whooshes, impacts, risers, downlifters, sub drops and FM chimes to 24-bit WAV, with repeatable takes and a sidecar giving the sync anchor.
- Defines an interface sound family in JSON and plays it identically from NumPy and from the Web Audio API.
- Provides the primitives: polyBLEP oscillators, noise colours, envelopes, cookbook and state variable filters, FM, saturation, room, mixing.
- Draws spectrogram sheets and fails files that clip, click, carry DC, are cut off or collapse in mono.
- Teaches the decisions: which layers a hit needs, how to place a riser, what survives a phone speaker.

## Use cases

- A product advert needs a build, a hit and a tail that land on specific frames.
- A software demo video needs click, toggle and success sounds that match the real product.
- A web app wants a small sound family with no audio files to download.
- A game prototype needs several takes of the same effect.
- A generated sound clicks, whistles or sounds flat and needs diagnosing.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-procedural-sound-generation --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-procedural-sound-generation --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-procedural-sound-generation.git ~/.claude/skills/procedural-sound-generation
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-procedural-sound-generation.git "$HOME\.claude\skills\procedural-sound-generation"`. For a single project, clone into `.claude/skills/procedural-sound-generation` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/procedural-sound-generation`.

To update: `npx skills update procedural-sound-generation --global`. To remove: `npx skills remove procedural-sound-generation --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a task matches its description, or you can call it with `/procedural-sound-generation`.

```text
/procedural-sound-generation make a whoosh for a card that flies left to right and is closest at frame 34 of 30 fps
Synthesise a heavy impact for our logo landing, with four takes
Build a 4 second riser that stops three frames before the cut at 12.4 s, in D
Create click, toggle, success and error sounds for our web app and wire them to the buttons
My Python-generated sweep has a click at the end and a strange whistle. Fix it
Make this sub drop audible on a phone
```

## Example output

`examples/advanced/build_reveal.py` places a riser, impact, sub drop, downlifter and chime around frame 90 of a 25 fps sequence.

![Spectrogram of the reveal mix: rising noise and saws, a silent gap, then the hit and tail](assets/previews/reveal-hit.png)

Rendered and drawn by `scripts/make_previews.py`. Its report: hit at 3.6 s, RMS -26.3 dBFS before the 120 ms gap, silence in it, -11.2 dBFS after the hit, mix peak -2.0 dBTP.

![Riser, downlifter, sub drop and FM chime](assets/previews/effects-motion.png)

Riser, downlifter, sub drop and chime (`scripts/make_previews.py`).

![The nine interface sounds](assets/previews/ui-sounds.png)

The interface family rendered from `templates/ui-sounds.json` (`scripts/make_previews.py`).

![Spectra of a naive and a polyBLEP sawtooth](assets/previews/aliasing.png)

Why the oscillators are band-limited: a 2489 Hz sawtooth without and with polyBLEP (`scripts/make_previews.py`).

Samples to play: [whoosh](assets/samples/whoosh_fast.ogg), [impact](assets/samples/impact_tight.ogg), [riser](assets/samples/riser_3s.ogg), [sub drop](assets/samples/sub_drop.ogg), [chime](assets/samples/chime_reveal.ogg), [success](assets/samples/ui_success.wav), [notification](assets/samples/ui_notification.wav). Their measurements are in [measurements.json](assets/samples/measurements.json).

## Compatibility

| Item | Status |
|---|---|
| Python 3.13.14, NumPy 2.5.5, SciPy 1.18.1 | Tested |
| Node.js 26.15.1, Chrome 159 headless, playwright-core 1.63.0 | Tested |
| Edge 159 headless | Tested |
| Firefox, Safari, mobile browsers | Documented, not tested |
| Python 3.10 to 3.12, macOS | Conceptual |

Full matrix: [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: Claude Code only.

To run the scripts:

- Python 3.10 or newer with NumPy and SciPy.
- matplotlib for spectrogram images; soundfile for OGG output and non-WAV input.
- For the live module: a browser with Web Audio. For the headless parity check: Node.js 18 or newer, `npm install` in `examples/intermediate`, and Chrome or Edge.

## Repository structure

```text
SKILL.md                      the working method Claude follows
references/                   fundamentals, workflows, techniques, QC, sources
scripts/synth.py              synthesis library
scripts/sfx.py                effect recipes and sound sets
scripts/uispec.py             offline renderer for the UI spec
scripts/webaudio/             live Web Audio renderer
scripts/spectrogram.py        waveform and spectrogram sheets
scripts/check_audio.py        pass or fail checks
scripts/make_previews.py      rebuilds assets/
templates/                    sound set and UI sound specs
examples/                     basic, intermediate, advanced
assets/                       generated previews and samples
tests/                        pytest suite
```

## Testing and validation

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

The tests check oscillator frequencies and amplitudes, aliasing reduction, noise slopes, filter gains, the state variable filter against the cookbook filters, FM sidebands against Bessel functions, WAV round trips, recipe determinism, anchors and spectral movement, the templates, the examples and the committed UI samples. JavaScript tests run when Node.js is present; the Chrome parity test runs only after `npm install` in `examples/intermediate` and is skipped otherwise, including in CI.

Local result: 84 passed, 0 failed, 0 skipped, with Python 3.13.14, Node.js 26.15.1 and Chrome 159 on Windows 11 (83 passed, 1 skipped before `npm install`).

Not tested: how anything sounds to a listener, browsers other than headless Chrome and Edge, and operating systems other than Windows. CI runs the validator and tests on Ubuntu.

## Troubleshooting

- "would clip; normalise it first": lower layer gains or call `synth.normalise`.
- A riser fails the tail check: keep its `.sound.json` beside it, or pass `--max-tail 0`.
- No sound on a web page: start the audio from a click.
- The demo page is blank from disk: serve the folder over HTTP.

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Can I use the sounds commercially?** The code is MIT licensed, and the samples here are generated by it with no third-party audio.

**Will the same seed give the same file elsewhere?** The noise integers will. Filtering arithmetic may differ in the last bits between platforms.

**Why not use a sample library?** Often you should, especially for real-world sources. Synthesis suits abstract, designed and interface sounds, and cases where you need to change the sound to fit the timing.

**Does it make music?** No.

## Known limitations

- Nobody has listened to the samples as part of this release; they are checked by measurement only.
- The room is shaped noise without early reflections.
- Oscillators use two-sample polyBLEP. Bright held tones keep measurable aliasing (-27 dB inharmonic energy for a 2489 Hz sawtooth) unless low-passed, oversampled or built additively.
- The Web Audio module covers the interface family, not the large effects.
- Sample-by-sample parity was measured in Chrome and Edge only.
- True peak is a 4x oversampled estimate, not a certified meter.

## Related skills

- [cinematic-sound-design](https://github.com/cbevss/claude-cinematic-sound-design): spotting and placing sound against picture.
- [audio-mastering](https://github.com/cbevss/claude-audio-mastering): loudness, limiting and delivery.
- [music-supervision](https://github.com/cbevss/claude-music-supervision): choosing and clearing music.
- [audio-reactive-animation](https://github.com/cbevss/claude-audio-reactive-animation): animation driven by audio.
- [ui-motion-design](https://github.com/cbevss/claude-ui-motion-design): the interface movement these sounds accompany.
- [cinematic-logo-reveals](https://github.com/cbevss/claude-cinematic-logo-reveals): reveals timed to a sting.

The full collection is listed at [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to report problems and propose changes.

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE)
