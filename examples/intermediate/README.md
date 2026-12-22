# Intermediate: one UI sound family, two renderers

A product demo video needs the same interface sounds the product plays. `templates/ui-sounds.json` is rendered by NumPy for the video and by Web Audio for the product, and the two are compared sample by sample.

From this folder:

```bash
npm install
node render_offline.mjs --out out/web
python compare.py --web out/web
node demo_check.mjs
```

Expected results:

- `render_offline.mjs`: nine WAVs from `OfflineAudioContext` in headless Chrome.
- `compare.py`: a row per sound; exit 0 when every sample is within -40 dB of the offline render relative to its peak. Here the worst was -105.8 dB.
- `demo_check.mjs`: `{"buttons":9, ... "droppedBeforeGesture":true,"errors":[]}`. It also asks for a sound before any click and confirms that it is dropped.

To try the sounds yourself, run `python -m http.server 8000 --bind 127.0.0.1` in the repository root and open `http://127.0.0.1:8000/examples/intermediate/index.html`.

Status: Tested with Node.js 26.15.1, playwright-core 1.63.0, Chrome 159.0.8154.113 and Edge 159.0.4402.72 headless (`--channel msedge`), Python 3.13.14. The demo page was clicked through with audio muted; it was not listened to.
