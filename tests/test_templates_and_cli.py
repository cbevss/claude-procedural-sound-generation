"""Templates, command lines, examples and committed assets."""
import importlib.util
import json
import subprocess
import sys

import numpy as np
import pytest

import sfx
import synth
import uispec
from conftest import ROOT

UI = ROOT / "templates" / "ui-sounds.json"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ui_spec_is_valid_and_quiet_enough():
    spec = uispec.load(UI)
    for name in spec["sounds"]:
        audio = uispec.render(spec, name)
        assert synth.true_peak_db(audio) < -6.0, name
        assert abs(audio[0]) < 1e-3 and abs(audio[-1]) < 1e-3, name


def test_ui_validation_reports_problems():
    spec = json.loads(UI.read_text(encoding="utf-8"))
    spec["sounds"]["click"]["layers"][1]["gain"] = 0.9
    spec["sounds"]["tap"]["layers"][0].pop("glide")
    spec["sounds"]["hover"]["layers"][0]["wave"] = "saw"
    text = " ".join(uispec.validate(spec))
    assert "gains add to" in text and "needs glide" in text and "unknown key 'wave'" in text


def test_wrong_json_type_is_reported_not_raised(tmp_path, capsys):
    spec = json.loads(UI.read_text(encoding="utf-8"))
    spec["sounds"]["hover"]["layers"][0]["freq"] = "high"
    (tmp_path / "ui.json").write_text(json.dumps(spec), encoding="utf-8")
    assert uispec.main([str(tmp_path / "ui.json"), "--validate"]) == 2
    assert "wrong JSON type" in capsys.readouterr().err


def test_xorshift_known_values():
    # seed 1: x ^= x << 13 gives 8193, >> 17 leaves it, << 5 gives 270369
    assert uispec.xorshift32(1, 1)[0] == pytest.approx(270369 / 2147483648 - 1)


def test_sound_set_is_valid():
    spec = sfx.load_set(ROOT / "templates" / "sound-set.json")
    assert {entry["recipe"] for entry in spec["sounds"]} == set(sfx.RECIPES)


@pytest.mark.parametrize("script", ["synth.py", "sfx.py", "uispec.py", "spectrogram.py", "check_audio.py",
                                    "make_previews.py"])
def test_help_exits_zero(script):
    done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / script), "--help"], capture_output=True)
    assert done.returncode == 0, done.stderr.decode()


@pytest.mark.parametrize("script", ["basic/swoosh.py", "intermediate/compare.py", "advanced/build_reveal.py"])
def test_example_help_exits_zero(script):
    done = subprocess.run([sys.executable, "-B", str(ROOT / "examples" / script), "--help"], capture_output=True)
    assert done.returncode == 0, done.stderr.decode()


def test_basic_example(tmp_path):
    assert load(ROOT / "examples" / "basic" / "swoosh.py").main(["--out", str(tmp_path)]) == 0
    assert (tmp_path / "swoosh.wav").is_file()


def test_reveal_places_anchors_and_stems_sum_to_the_mix():
    module = load(ROOT / "examples" / "advanced" / "build_reveal.py")
    cue = json.loads((ROOT / "examples" / "advanced" / "reveal-cue.json").read_text(encoding="utf-8"))
    total, stems, report = module.build(cue)
    assert len(total) == synth.samples(cue["length_frames"] / cue["fps"])
    assert np.allclose(sum(stems.values()), total, atol=1e-12)
    assert report["hit_s"] == pytest.approx(3.6)
    assert report["rms_in_gap_db"] < report["rms_before_gap_db"] - 40
    after = total[synth.samples(3.6):synth.samples(4.3)]
    levels = [synth.lin_to_db(np.sqrt(np.mean(after[i:i + 2400] ** 2))) for i in range(0, len(after) - 2400, 1200)]
    assert np.max(levels - np.minimum.accumulate(levels)) < 1.5  # the low layers do not cancel after the hit
    build = next(layer for layer in report["layers"] if layer["stem"] == "build")
    assert build["start_s"] + 3.0 == pytest.approx(3.6 - 3 / 25, abs=1e-4)


def test_committed_ui_samples_match_the_spec():
    spec = uispec.load(UI)
    for name in spec["sounds"]:
        audio, sr = synth.read_audio(ROOT / "assets" / "samples" / f"ui_{name}.wav")
        expected = uispec.render(spec, name)
        assert sr == spec["sample_rate"] and len(audio) == len(expected)
        assert np.max(np.abs(audio - expected)) < 4 / 32768, name


def test_committed_samples_are_small():
    files = list((ROOT / "assets" / "samples").iterdir())
    assert files and all(path.stat().st_size < 300_000 for path in files)
