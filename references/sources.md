# Sources

| Source | URL | Version or date of the source | Used for | Checked |
|---|---|---|---|---|
| W3C, Web Audio API 1.1 | https://www.w3.org/TR/webaudio-1.1/ | Working Draft, 22 September 2026 | Biquad formulas and Q in dB, automation formulas and restrictions, parameter defaults, oscillator coefficients, compressor makeup gain, context states | 2026-12-22 |
| W3C, Audio EQ Cookbook (R. Bristow-Johnson) | https://www.w3.org/TR/audio-eq-cookbook/ | Working Group Note, 8 June 2021 | Biquad coefficients | 2026-12-22 |
| MDN, AudioParam.exponentialRampToValueAtTime | https://developer.mozilla.org/en-US/docs/Web/API/AudioParam/exponentialRampToValueAtTime | 26 July 2024 | Ramp behaviour | 2026-12-22 |
| MDN, Web Audio best practices | https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API/Best_practices | 27 August 2026 | Autoplay, parameter scheduling | 2026-12-22 |
| MDN, OfflineAudioContext constructor | https://developer.mozilla.org/en-US/docs/Web/API/OfflineAudioContext/OfflineAudioContext | current page | Offline rendering | 2026-12-22 |
| Chrome for Developers, autoplay policy | https://developer.chrome.com/blog/autoplay | current page | User gesture requirement | 2026-12-22 |
| NumPy, random compatibility policy | https://numpy.org/doc/stable/reference/random/compatibility.html | current stable | Stream guarantees | 2026-12-22 |
| NumPy, PCG64 | https://numpy.org/doc/stable/reference/random/bit_generators/pcg64.html | current stable | Integer stream guarantee | 2026-12-22 |
| SciPy, sosfilt | https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html | 1.18.0 manual | Second-order sections | 2026-12-22 |
| SciPy, resample_poly | https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.resample_poly.html | 1.18.0 manual | Oversampling, true peak | 2026-12-22 |
| SciPy, ShortTimeFFT | https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.ShortTimeFFT.html | 1.18.0 manual | Spectrograms | 2026-12-22 |
| SciPy, scipy.io.wavfile.write | https://docs.scipy.org/doc/scipy/reference/generated/scipy.io.wavfile.write.html | 1.18.0 manual | WAV formats (24-bit writing is done with the standard library instead) | 2026-12-22 |
| SciPy, scipy.special.jv | https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.jv.html | current | FM sideband test | 2026-12-22 |
| A. Simper (Cytomic), linear trapezoidal state variable filter | https://cytomic.com/files/dsp/SvfLinearTrapOptimised2.pdf | 2013, amended 2016 | State variable filter; the implementation was also checked numerically against the cookbook filters | 2026-12-22 |
| Valimaki, Pekonen, Nam, synthesis of bandlimited classical waveforms (PolyBLEP), JASA 131(1) | https://mac.kaist.ac.kr/pubs/ValimakiPeknenNam-jasa2012.pdf | January 2012 | polyBLEP residuals | 2026-12-22 |
| J. Chowning, synthesis of complex audio spectra by frequency modulation, JAES 21(7) | https://web.eecs.umich.edu/%7Efessler/course/100/misc/chowning-73-tso.pdf | September 1973 | FM spectra, bandwidth, bell and drum parameters | 2026-12-22 |
| J. O. Smith, example synthesis of 1/f noise | https://ccrma.stanford.edu/~jos/sasp/Example_Synthesis_1_F_Noise.html | online book | Pink noise background (the library shapes in the frequency domain instead) | 2026-12-22 |
| OpenStax University Physics, the Doppler effect | https://openstax.org/books/university-physics-volume-1/pages/17-7-the-doppler-effect | current page | Doppler factor (the recipe uses c = 343 m/s) | 2026-12-22 |
| J. Neuhoff, perceptual bias for rising tones, Nature 395 (abstract record) | https://ideas.repec.org/a/nat/nature/v395y1998i6698d10.1038_25862.html | September 1998 | Rising level perception (harmonic tones) | 2026-12-22 |
| ITU-R BS.1770 | https://www.itu.int/rec/R-REC-BS.1770 | BS.1770-5, November 2023 (record page) | True peak and loudness definitions | 2026-12-22 |
| Playwright, browsers | https://playwright.dev/docs/browsers | current page | Driving installed Chrome headless | 2026-12-22 |

The xorshift shift triple 13, 17, 5 is G. Marsaglia's ("Xorshift RNGs", Journal of Statistical Software 8, 2003); the paper was not re-opened for this work, and the generator here is verified only for agreement between the Python and JavaScript versions.

Recipe parameter values, level targets, durations for interface sounds and the quality-control thresholds are this skill's own working choices, not taken from a standard.
