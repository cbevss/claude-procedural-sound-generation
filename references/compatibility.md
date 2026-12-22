# Compatibility

Statuses: `Tested` (run here), `Documented, not tested` (from documentation), `Conceptual` (reasoned only).

Test machine: Windows 11, x64.

| Item | Version | Status |
|---|---|---|
| Python | 3.13.14 | Tested |
| Python 3.10 to 3.12 | | Conceptual: no newer syntax is used |
| NumPy | 2.5.5 | Tested |
| SciPy | 1.18.1 | Tested |
| SciPy before 1.12 | | Documented, not tested: `spectrogram.py` needs `ShortTimeFFT`, added in 1.12 |
| matplotlib | 3.11.2 | Tested |
| soundfile (OGG samples, non-WAV input) | 0.14.0 | Tested (writing OGG) |
| Node.js | 26.15.1 | Tested |
| playwright-core | 1.63.0 | Tested |
| Google Chrome, headless, OfflineAudioContext | 159.0.8154.113 | Tested |
| Demo page with a live AudioContext | Chrome 159 headless, output muted | Tested: clicks run without page errors; nothing was listened to |
| Microsoft Edge headless (`--channel msedge`), OfflineAudioContext and demo page | 159.0.4402.72 | Tested |
| Firefox, Safari, mobile browsers | | Documented, not tested: standard Web Audio API only |
| Calls before the first gesture are dropped, then a click plays | Chrome 159 headless | Tested by `demo_check.mjs` |
| `interrupted` context state, autoplay rules in other browsers | | Documented, not tested |
| Linux and macOS | | Conceptual: paths use `pathlib`; CI runs the Python tests on Ubuntu once published |
| Effect recipes at 44.1 and 96 kHz | | Tested: every recipe rendered and passed the checks |
| Other sample rates | | Conceptual: `sfx.py` refuses rates below 32 kHz |
| 16-bit and 24-bit PCM WAV | | Tested: round trip |
| Perceived quality of any sound | | Not tested: levels, spectra and timing were measured; nobody listened |
