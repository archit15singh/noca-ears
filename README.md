# NOCA Ears

Can a browser agent tune a synth using only the sound that comes back after each click?

[Hear the NOCA run](evidence/noca/sequence.wav) · [Reference](evidence/noca/reference.wav) · [Starting patch](evidence/noca/start.wav) · [Final patch](evidence/noca/final.wav)

The first NOCA run started 22 semitones low with the wrong waveform and gain. The agent reached the target in 15 adjustments. Try the controls yourself by opening [synth.html](synth.html) locally in a browser. Start at low volume.

![Recorded browser evaluation showing the aligned oscillator traces](evidence/playwright/match.png)

## Reproduce

Use Python 3.11+ with NumPy and Playwright. No model key, microphone, or audio hardware is required.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest -v
python run.py --seed 2026 --trials 20 --out runs/browser
```

Use a fresh output directory each time. Add `--headed` to watch the controls move. Automated mode renders silently. Play the resulting `sequence.wav` to hear the first reference, starting patch and subsequent adjustments. Each report contains every observation and action.

### Bring your own reference

```sh
python make_tone.py
python ears.py a4.wav
python run.py --reference a4.wav --trials 4 --out runs/wav
```

The example synthesizes a phase-shifted cosine in Python, independent of Chromium. Substitute your own PCM16, 48 kHz mono or stereo file. The observer reads its first half second. A steady single note works best. The synth can only represent semitones from MIDI 36 to 84, even gain settings from −40 to −14 dB and four oscillator types. An unreachable target can exhaust the 24-move budget. Failed matches exit nonzero.

### Drive it with NVIDIA NOCA

For the [standalone browser controller](https://github.com/NVIDIA/NOCA/tree/main/controllers/browser_controller) on this same host, start an isolated instance with Chromium, TLS and token authentication. Export the controller's `NOCA_SERVICE_TLS_CA_FILE` and `NOCA_SERVICE_AUTH_TOKEN_FILE` paths in the client shell. The controller must accept HTTPS at localhost port 8001 and reach the loopback instrument. Use a private test profile. Never commit service files.

```sh
python run.py --noca --seed 84 --trials 3 --out runs/noca
```

The [adapter](noca.py) obtains fresh button indices for each click and cleans up the session. NOCA handles browser interaction. This independent project supplies its own deterministic signal-processing policy and does not evaluate NVIDIA's native planner.

## Measured runs

| Browser driver | Reference | Passed | Adjustments | Evidence |
| --- | --- | ---: | ---: | --- |
| Playwright Chromium | Randomized browser tones | 20/20 | 139 | [Report](evidence/playwright/report.json) |
| NOCA browser controller | Randomized browser tones | 3/3 | 28 | [Report](evidence/noca/report.json) · [Screenshot](evidence/noca/match.jpg) |
| Playwright Chromium | One external A4, four starting patches | 4/4 | 28 | [Report](evidence/external/report.json) · [Audio](evidence/external/sequence.wav) |

Each internal target and start is sampled from MIDI 48–72, four waveforms and seven gains. The test harness knows the parameters. The policy receives only PCM via its click callback. Playback uses the same deterministic oscillator for internal targets and candidates. These small, clean experiments don't establish performance on speech, polyphonic music or arbitrary desktop apps.

## Where the audio comes from

Each UI click renders 24,000 float samples in Chromium's Web Audio OfflineAudioContext. The instrument sends those samples to an ephemeral loopback server. This is an instrumented output tap, with no system-wide audio capture. The separate WAV reader works with recordings from other applications.

[ears.py](ears.py) estimates fundamental frequency by interpolating a windowed FFT peak, compares relative harmonics 2–6, and measures RMS level. The agent adjusts pitch first, cycles waveforms and then corrects gain. Stopping requires pitch error within 5 cents, harmonic distance at most 0.035 and level error within 0.25 dB.

An independent check compares the raw final waveform to the target before WAV encoding. Internal peak absolute error must be below 0.00001. For external files, phase can differ, so the relative L2 error of Hann-windowed magnitude spectra must be below 3%. A non-match remains a failure even if the policy stopped.

To reuse the controller, import `ears.match` and supply a callback taking a button label and returning fresh mono 48 kHz samples. For another control vocabulary, use `ears.hear` directly and map the errors to your own actions. See [run.py](run.py) for both browser adapters and the evaluation protocol.
