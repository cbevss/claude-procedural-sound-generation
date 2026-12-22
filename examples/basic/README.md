# Basic: a swoosh from three primitives

Demonstrates noise, an exponential filter sweep and one envelope, which is the core of most transition sounds.

Command, from this folder:

```bash
python swoosh.py --out out
```

Expected result: `out/swoosh.wav`, 0.45 s stereo, and the line

```text
swoosh.wav: 0.45 s, -6.0 dBTP, peak at 0.1563 s, mono fold -0.09 dB
```

The loudest sample is in noise, so it moves with the seed; the envelope peaks at about 0.19 s.

Status: Tested with Python 3.13.14, NumPy 2.5.5, SciPy 1.18.1.
