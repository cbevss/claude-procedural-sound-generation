# Quality control

## Per file (automated)

```bash
python scripts/check_audio.py sfx
python scripts/check_audio.py ui --max-onset-ms 10
```

| Check | Limit | Why |
|---|---|---|
| True peak | at or below -1 dBTP | Headroom for lossy encoding, which raises peaks |
| DC offset | at or below -60 dBFS | Headroom and clicks at cuts |
| First and last sample | below -54 dBFS | A step is a click |
| Peak of last 5 ms | below -40 dBFS | Truncated tail (waived for risers) |
| Mono fold-down | loses no more than 4.5 dB | Phones and many rooms sum to mono; independent noise in two channels costs 3 dB |
| Sample rate | 48000 | Video delivery |
| Onset (optional) | at or before 10 ms | Triggered sounds must not feel late |

These limits are this skill's working thresholds, not a broadcast specification.

## Per effect (by eye, on the spectrogram)

- [ ] The sweep goes the direction the picture moves or builds.
- [ ] The anchor line sits on the feature it names.
- [ ] `peak_above_500hz_dbfs` is within 15 dB of the true peak for anything that must be heard on a phone.
- [ ] The low end decays smoothly, without pumping.
- [ ] No straight lines crossing a sweep in the opposite direction (aliasing).
- [ ] The tail fades into black, not into a vertical edge.

## Per effect (by ear)

- [ ] On the target device, at low volume, the event is still identifiable.
- [ ] On headphones: no clicks, whistles or unintended ringing.
- [ ] Against picture: it feels on the frame. Check at full speed, not by scrubbing.
- [ ] Weight matches the object: a small object does not boom.

## Per set

- [ ] One family: related pitches, attack character and brightness.
- [ ] Frequent sounds are quieter and shorter than rare ones.
- [ ] Repeated sounds have takes.
- [ ] The set file or commands that rebuild every WAV are saved with the project, with seeds.
- [ ] Anchors are listed for whoever places the sounds.
- [ ] Any non-synthesised ingredient (impulse response, sample) has a recorded licence.
- [ ] The hand-off says who listened, on what, or that nobody has.
