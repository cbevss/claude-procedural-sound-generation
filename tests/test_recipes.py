"""The effect recipes: determinism, sync anchors, spectral movement and delivery checks."""
import json

import numpy as np
import pytest
from scipy import signal

import check_audio
import sfx
import synth

SR = 48000
NAMES = sorted(sfx.RECIPES)


@pytest.fixture(scope="module")
def rendered():
    return {name: sfx.render(name, seed=3) for name in NAMES}


@pytest.mark.parametrize("name", NAMES)
def test_recipe_is_deterministic(rendered, name):
    again, _, _ = sfx.render(name, seed=3)
    assert np.array_equal(again, rendered[name][0])


@pytest.mark.parametrize("name", NAMES)
def test_recipe_passes_the_asset_checks(rendered, name):
    audio, anchors, _ = rendered[name]
    limits = dict(check_audio.LIMITS)
    if "end_s" in anchors:
        limits["max_tail"] = 0.0
    _, fails = check_audio.check(audio, SR, limits)
    assert fails == []
    assert synth.true_peak_db(audio) == pytest.approx(sfx.RECIPES[name][1], abs=0.05)


def level(audio, start, stop):
    part = audio[synth.samples(start):synth.samples(stop)]
    return synth.lin_to_db(np.sqrt(np.mean(part ** 2)))


def centroid(audio, start, stop):
    part = audio[synth.samples(start):synth.samples(stop)]
    return synth.measure(part)["centroid_hz"]


def test_whoosh_is_loudest_at_the_pass_anchor_and_moves_across(rendered):
    audio, anchors, _ = rendered["whoosh"]
    t0 = anchors["pass_s"]
    assert level(audio, t0 - 0.03, t0 + 0.03) > level(audio, 0.05, 0.11) + 12
    early, late = audio[: synth.samples(t0 - 0.1)], audio[synth.samples(t0 + 0.1):]
    assert np.sum(early[:, 0] ** 2) > np.sum(early[:, 1] ** 2)
    assert np.sum(late[:, 1] ** 2) > np.sum(late[:, 0] ** 2)


def test_impact_starts_at_once_and_darkens(rendered):
    audio, anchors, _ = rendered["impact"]
    assert anchors["hit_s"] == 0.0 and synth.measure(audio)["onset_ms"] < 1.0
    assert centroid(audio, 0.0, 0.01) > 4 * centroid(audio, 0.3, 0.6)


def low_end_rebound_db(audio):
    """Largest rise in the level below 65 Hz after it has started to fall."""
    low = signal.sosfiltfilt(signal.butter(4, 65, fs=SR, output="sos"), audio.mean(axis=1))
    envelope = 20 * np.log10(np.abs(signal.hilbert(low)))[synth.samples(0.02):synth.samples(0.6):480]
    return np.max(envelope - np.minimum.accumulate(envelope))


def test_impact_low_end_decays_without_beating(rendered):
    assert low_end_rebound_db(rendered["impact"][0]) < 3
    # 58 Hz over a 43 Hz sub is the mistake the default avoids.
    assert low_end_rebound_db(sfx.render("impact", {"body_end_hz": 58}, seed=3)[0]) > 10


def test_whoosh_level_is_not_spent_on_rumble(rendered):
    assert synth.measure(rendered["whoosh"][0])["below_100hz_db"] < -10


def test_riser_refuses_a_tone_that_would_alias():
    with pytest.raises(ValueError, match="alias"):
        sfx.render("riser", {"tone_start_hz": 2000})


def test_riser_climbs_and_stops_dead(rendered):
    audio, anchors, _ = rendered["riser"]
    end = anchors["end_s"]
    assert level(audio, end - 0.3, end - 0.01) > level(audio, 0.2, 0.5) + 20
    assert centroid(audio, end - 0.3, end - 0.01) > 2 * centroid(audio, 0.2, 0.5)


def test_downlifter_falls(rendered):
    audio = rendered["downlifter"][0]
    assert centroid(audio, 0.0, 0.3) > 2 * centroid(audio, 1.3, 1.6)


def test_sub_drop_pitch_falls(rendered):
    audio = rendered["sub_drop"][0]
    def pitch(a, b):
        part = audio[synth.samples(a):synth.samples(b)]
        spectrum = np.abs(np.fft.rfft(part * np.hanning(len(part)), 1 << 17))
        return np.argmax(spectrum) * SR / (1 << 17)
    assert pitch(0.02, 0.3) > 1.8 * pitch(1.1, 1.4)


def test_takes_differ_but_repeat():
    first, _, base = sfx.render("whoosh", seed=3, take=0)
    second, _, moved = sfx.render("whoosh", seed=3, take=1)
    assert base["speed"] != moved["speed"]
    assert np.array_equal(second, sfx.render("whoosh", seed=3, take=1)[0])
    assert abs(moved["speed"] / base["speed"] - 1) <= 0.15


def test_bad_parameters_are_refused():
    with pytest.raises(ValueError, match="unknown recipe"):
        sfx.render("laser")
    with pytest.raises(ValueError, match="no parameter"):
        sfx.render("whoosh", {"wobble": 1})
    with pytest.raises(ValueError, match="Nyquist"):
        sfx.render("chime", {"pitch_hz": 6000})


def test_sidecar_records_anchors(tmp_path):
    assert sfx.main(["render", "riser", "--set", "duration=1.0", "--out", str(tmp_path)]) == 0
    record = json.loads((tmp_path / "riser.sound.json").read_text(encoding="utf-8"))
    assert record["anchors"]["end_s"] == 1.0 and record["sample_rate"] == SR
    assert (tmp_path / record["file"]).is_file()
    assert check_audio.main([str(tmp_path)]) == 0


def test_checker_fails_a_click_and_a_cut_tail(tmp_path):
    synth.write_wav(tmp_path / "bad.wav", synth.osc("sine", 440.0, 4800, phase=0.25) * 0.5)
    assert check_audio.main([str(tmp_path / "bad.wav")]) == 1
    assert check_audio.main([str(tmp_path / "missing.wav")]) == 2
    synth.write_wav(tmp_path / "empty.wav", np.zeros(0))
    assert check_audio.main([str(tmp_path / "empty.wav")]) == 2
