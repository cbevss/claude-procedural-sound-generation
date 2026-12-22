# Workflows

Commands assume the skill folder is the current directory; from elsewhere prefix the script path.

## Contents

- Whoosh
- Impact
- Riser into a hit
- Sub drop and downlifter
- Interface sound family
- A batch for a project

## Whoosh

1. Get from the picture: the frame where the object is closest to the camera, how long it is visibly moving, its direction across the frame, its apparent size.
2. Map them: `duration` = visible travel plus about 0.1 s each side; `peak_at` = closest frame as a fraction; `direction` 1 for left to right, -1 for right to left; small and fast = `speed` 35 to 50, `high_hz` 4000; large and slow = `speed` 8 to 15, `high_hz` 1200 to 1600, `body_db` -2, `floor_hz` 50 to 60 if the playback system has a subwoofer.
3. Render: `python scripts/sfx.py render whoosh --set duration=0.6 --set direction=-1 --seed 7 --out sfx`.
4. Place the file at `event_time - pass_s`, reading `pass_s` from that take's own sidecar: takes vary the duration, so their anchors differ.
5. Check: the spectrogram peaks at the anchor; in mono it keeps its arc.

Decision: a move with no pass (a zoom or wipe) has no closest point. Use `examples/basic/swoosh.py` as the pattern, where level and cutoff follow the move's own easing curve.

## Impact

1. Judge the object: mass sets `body_start_hz`/`body_end_hz` and `body_t60`; material sets the click and debris; the space sets `room_t60`.

| Object | body start/end | sub_hz | body_t60 | debris_hz | room_t60 |
|---|---|---|---|---|---|
| Small device set down | 320 / 90 Hz | 45 | 0.2 s | 5000 | 0.4 s |
| Product landing, logo | 190 / 86 Hz | 43 | 0.55 s | 7000 | 1.4 s |
| Very large structure | 120 / 64 Hz | 32 | 0.9 s | 3000 | 2.5 s |

Keep the body's end at twice `sub_hz` or higher. Set `duration` to at least `room_t60`.

2. Render and place at `event_time` (`hit_s` is 0).
3. Check on a small speaker, and compare `peak_above_500hz_dbfs` with the true peak in the sidecar: within 12 to 15 dB is a workable target for a hit that must read on a phone (a working figure, not a standard). If it falls short, raise `click_db` and `debris_db`, or raise the body pitch. Do not simply raise the sub.

## Riser into a hit

1. Fix the hit frame first. The riser's `end_s` = hit time minus the gap.
2. Choose length from the edit: one or two bars of the music, or the length of the shot it builds over.
3. Render with that `duration`. If the music has a key, set `tone_start_hz` to its root and `octaves` to a whole number so it ends on the root.
4. Gap: 2 to 4 frames of true silence, with the reverb and music dipped as well. Contrast, more than level, makes the hit.
5. Verify: render the composite and compare RMS before the gap, in it and after the hit (`examples/advanced/build_reveal.py` prints all three).

Listeners overestimate the change in a rising tone relative to an equal falling one (Neuhoff, 1998, reported for harmonic tones, so apply it to the tonal layer and not to the noise). Start the riser 6 dB under the hit and raise it by ear.

## Sub drop and downlifter

1. Both start on the hit (`start_s` = 0). Under an `impact`, set that impact's `sub_db` to -60 and the drop's `start_hz` to 60, so that one layer owns the low end and the drop never crosses the body's pitch. In the reveal example, crossing it left a 5 dB hole after the hit.
2. Sub drop: `end_hz` 30 to 40 for cinema and headphones. For phone-first delivery add a second copy an octave or two up, quieter, because a 31 Hz fundamental and its 93 Hz third harmonic are both inaudible on most phones.
3. Downlifter: keep it 10 dB or more under the hit; it is the room emptying, not a second event.
4. Never run a long sub drop under voice-over.

## Interface sound family

1. List the actions and how often each happens. Frequency of use sets level: hover and keypress quietest and shortest, errors and notifications more present.
2. Fix one family: one scale or interval set, one attack character, one brightness ceiling. The bundled family uses sine tones, rising for "on" and success, falling for "off" and error.
3. Edit a copy of `templates/ui-sounds.json`. Keep the gains of a sound summing to 1.0 or less.
4. `python scripts/uispec.py spec.json --validate`, then render with `--out ui`.
5. Live: import `scripts/webaudio/ui-sounds.mjs`, give it the same JSON, call `play(name)` from event handlers. `play` returns null, and plays nothing, before the visitor's first gesture.

   ```js
   import { createUiPlayer } from "./ui-sounds.mjs";
   const spec = await (await fetch("./ui-sounds.json")).json();
   const ui = createUiPlayer(spec, { volume: 0.8 });
   saveButton.addEventListener("click", () => ui.play("success"));
   ```

6. In the product: offer mute and volume, never make sound the only signal of a state change, and do not play hover sounds on touch devices.
7. For a demo video, use the offline WAVs on the frame of the visible response, not of the cursor's arrival.
8. Parity: `examples/intermediate` renders the spec both ways and compares samples.

## A batch for a project

1. List events from the storyboard or cue sheet with frame numbers.
2. Write them into a sound set (`templates/sound-set.json` shows the shape): id, recipe, seed, overrides, use.
3. `python scripts/sfx.py set set.json --out sfx`, then `python scripts/check_audio.py sfx`.
4. Commit the set file, not only the WAVs, so any sound can be rebuilt and adjusted.
5. Hand the WAVs and sidecar anchors to whoever places them (cinematic-sound-design).
