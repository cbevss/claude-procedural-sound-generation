"""Known-answer tests for the synthesis primitives."""
import numpy as np
import pytest
from scipy import signal, special

import synth

SR = 48000


def peak_hz(x):
    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.argmax(spectrum) * SR / len(x)


@pytest.mark.parametrize("wave", ["sine", "saw", "square", "triangle"])
def test_oscillator_fundamental_is_at_its_frequency(wave):
    assert peak_hz(synth.osc(wave, 1000.0, SR, SR)) == pytest.approx(1000.0, abs=1.0)


@pytest.mark.parametrize("wave, gain", [("saw", 2 / np.pi), ("square", 4 / np.pi), ("triangle", 8 / np.pi ** 2)])
def test_bandlimited_waves_keep_their_fundamental(wave, gain):
    x = synth.osc(wave, 100.0, SR, SR)
    assert 2 * np.abs(np.fft.rfft(x))[100] / SR == pytest.approx(gain, rel=0.01)


@pytest.mark.parametrize("wave", ["saw", "square", "triangle"])
def test_polyblep_reduces_aliasing_by_more_than_10_db(wave):
    report = synth.aliasing_report(2489.0, wave)
    assert report["bandlimited_alias_db"] < report["naive_alias_db"] - 10


def test_sweep_integrates_frequency():
    n = SR
    x = synth.osc("sine", synth.glide(100.0, 1600.0, n, "exp"), n)
    crossings = np.flatnonzero((x[:-1] < 0) & (x[1:] >= 0))
    late = SR / np.diff(crossings)[-1]
    assert late == pytest.approx(1600.0, rel=0.03)


def test_drop_glide_endpoints():
    f = synth.glide(200.0, 50.0, SR, "drop", tau=0.03)
    assert f[0] == pytest.approx(200.0)
    assert f[synth.samples(0.03)] == pytest.approx(50 + 150 / np.e, rel=1e-3)
    assert f[-1] == pytest.approx(50.0, abs=1e-6)


@pytest.mark.parametrize("colour, slope", [("white", 0.0), ("pink", -3.01), ("brown", -6.02),
                                           ("blue", 3.01), ("violet", 6.02)])
def test_noise_slope_in_db_per_octave(colour, slope):
    f, power = signal.welch(synth.noise(SR * 8, colour, 3), SR, nperseg=8192)
    band = (f > 100) & (f < 10000)
    fitted = np.polyfit(np.log2(f[band]), 10 * np.log10(power[band]), 1)[0]
    assert fitted == pytest.approx(slope, abs=0.15)


def test_noise_is_seeded_and_layers_are_independent():
    a = synth.noise(4096, "pink", 5, "a")
    assert np.array_equal(a, synth.noise(4096, "pink", 5, "a"))
    assert not np.array_equal(a, synth.noise(4096, "pink", 6, "a"))
    assert abs(np.corrcoef(a, synth.noise(4096, "pink", 5, "b"))[0, 1]) < 0.2


def test_uniform_uses_the_guaranteed_pcg64_stream():
    raw = np.random.PCG64([9, 0]).random_raw(4)
    assert np.array_equal(synth.uniform(4, 9, ""), (raw >> np.uint64(11)) * 2.0 ** -53)


def test_envelopes_reach_minus_60_db():
    env = synth.perc(SR, 0.01, 0.5)
    assert env[synth.samples(0.01)] == pytest.approx(1.0)
    assert 20 * np.log10(env[synth.samples(0.51)]) == pytest.approx(-60.0, abs=0.01)


def test_adsr_holds_sustain_and_ends_at_zero():
    env = synth.adsr(SR, 0.01, 0.1, 0.5, 0.2)
    assert env[synth.samples(0.6)] == pytest.approx(0.5, abs=1e-3)
    assert env[0] == 0.0 and env[-1] == pytest.approx(0.0, abs=1e-9)


def test_cookbook_lowpass_matches_scipy_butterworth():
    ours = synth.biquad("lowpass", 1000.0)
    assert np.allclose(ours, signal.butter(2, 1000.0, fs=SR, output="sos"), atol=1e-12)


@pytest.mark.parametrize("kind, at_dc, at_f0, near_nyquist", [("lowshelf", 6, 3, 0), ("highshelf", 0, 3, 6),
                                                              ("peaking", 0, 6, 0)])
def test_shelf_and_peak_gains(kind, at_dc, at_f0, near_nyquist):
    _, h = signal.sosfreqz(synth.biquad(kind, 1000.0, 1.0, 6.0), worN=[1, 1000, 23999], fs=SR)
    assert 20 * np.log10(np.abs(h)) == pytest.approx([at_dc, at_f0, near_nyquist], abs=0.01)


def test_web_audio_lowpass_q_is_in_decibels():
    for q_db in (-3.01, 0.0, 12.0):
        _, h = signal.sosfreqz(synth.biquad("lowpass", 1000.0, q_db, web_audio=True), worN=[1000], fs=SR)
        assert 20 * np.log10(abs(h[0])) == pytest.approx(q_db, abs=0.01)


@pytest.mark.parametrize("mode, kind", [("low", "lowpass"), ("band", "bandpass"), ("high", "highpass")])
def test_svf_equals_the_cookbook_biquad_when_static(mode, kind):
    x = synth.noise(4800, "white", 1)
    assert np.allclose(synth.svf(x, 3000.0, 4.0, mode), synth.filt(x, kind, 3000.0, 4.0), atol=1e-9)


def test_svf_survives_an_audio_rate_cutoff_sweep():
    n = SR // 2
    cutoff = 2000 + 1900 * np.sin(2 * np.pi * 300 * np.arange(n) / SR)
    y = synth.svf(synth.noise(n, "white", 2), cutoff, 12.0, "band")
    assert np.all(np.isfinite(y)) and np.max(np.abs(y)) < 20


def test_fm_sidebands_follow_bessel_functions():
    y = synth.fm(2000.0, 300.0, 2.0, SR)
    spectrum = 2 * np.abs(np.fft.rfft(y)) / SR
    for k in range(-4, 5):
        assert spectrum[2000 + 300 * k] == pytest.approx(abs(special.jv(k, 2.0)), abs=0.002)
    assert synth.fm_top_frequency(200, 280, 10) == pytest.approx(200 + 280 * 11)


def test_saturation_keeps_unity_peak_and_adds_harmonics():
    x = synth.osc("sine", 50.0, SR)
    y = synth.saturate(x, 2.0)
    assert np.max(np.abs(y)) == pytest.approx(1.0, abs=0.01)
    spectrum = np.abs(np.fft.rfft(y))
    assert spectrum[150] > 0.1 * spectrum[50]


def test_pan_keeps_power():
    x = synth.noise(1000, "white", 1)
    for position in (-1, -0.3, 0, 0.8, 1):
        assert np.sum(synth.pan(x, position) ** 2) == pytest.approx(np.sum(x ** 2))


def test_mix_trims_a_layer_that_starts_before_zero():
    ramp = np.arange(4800.0)
    out = synth.mix([(ramp, -0.05, 0.0), (np.zeros(4800), 0.0, 0.0)])
    assert np.array_equal(out[:2400], ramp[2400:]) and not out[2400:].any()


def test_true_peak_sees_between_samples():
    x = np.sin(2 * np.pi * 12000 * np.arange(4800) / SR + np.pi / 4)
    assert synth.lin_to_db(np.max(np.abs(x))) == pytest.approx(-3.01, abs=0.01)
    assert synth.true_peak_db(x[:]) > -0.5


@pytest.mark.parametrize("bits", [16, 24])
def test_wav_round_trip(tmp_path, bits):
    x = np.stack((synth.osc("sine", 440.0, 4800) * 0.5, synth.osc("sine", 660.0, 4800) * 0.25), axis=1)
    path = synth.write_wav(tmp_path / "a.wav", x, SR, bits, seed=1)
    back, sr = synth.read_audio(path)
    assert sr == SR and back.shape == x.shape
    assert np.max(np.abs(back - x)) < 3.0 / 2 ** (bits - 1)


def test_wav_refuses_to_clip_or_write_nan(tmp_path):
    with pytest.raises(ValueError, match="clip"):
        synth.write_wav(tmp_path / "a.wav", np.array([0.0, 1.2]))
    with pytest.raises(ValueError, match="NaN"):
        synth.write_wav(tmp_path / "a.wav", np.array([0.0, np.nan]))
