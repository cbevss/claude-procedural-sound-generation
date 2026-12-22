# Advanced: a reveal hit for a fictional product

The end of an advert for an invented desk lamp: a three-second build, three frames of silence, the lamp switching on at frame 90 of 25 fps, then release. Five recipes, each placed by its sync anchor, written as full-length stems that sum to the mix.

From this folder:

```bash
python build_reveal.py --out out
python ../../scripts/check_audio.py out
```

`reveal-cue.json` holds the frame numbers, seeds, gains and overrides. To move the hit, change `hit_frame`; every layer follows.

Expected result: `reveal_mix.wav` (6.4 s), five stems, and a report including:

```text
"hit_s": 3.6
"rms_before_gap_db": -26.3
"rms_in_gap_db": -200.0
"rms_after_hit_db": -11.2
```

-200 is the report's floor for digital silence. The mix peaks at -2.0 dBTP and all six files pass `check_audio.py`.

The impact's own sub is switched off in the cue and the sub drop starts at 60 Hz, below the impact's body, so the two never beat or cancel.

Picture: `assets/previews/reveal-hit.png`, redrawn by `scripts/make_previews.py`.

Status: Tested with Python 3.13.14, NumPy 2.5.5, SciPy 1.18.1. Not listened to; balance the stems by ear against the real picture and music.
