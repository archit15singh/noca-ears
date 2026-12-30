# NOCA Ears

**[Play the daily Abyss Relay challenge](https://archit15singh.github.io/noca-ears/)** · Use stereo headphones at low volume. Check each ear before starting.

In **12 sounds**, listen for the higher tone and choose left, hold (center), or right. The pilot analyzes the same 120 ms stereo sample. In **Full race**, steer independently over four moves per gate. You and the pilot hear different mixes if you drift apart. Use the on-screen buttons or the left, down and right arrows.

The course changes at midnight UTC using the device clock. Copy your result to share a dated link with the same mode or save a PNG scorecard. Scores stay in the browser. No sign-in, microphone or leaderboard. The pilot knows the frequency and uses a fixed signal processing rule. The benchmark below covers the original 12 practice courses.

To run the static site locally, serve `docs` with `python3 -m http.server 8784 --bind 127.0.0.1 --directory docs`. With the Python prerequisites below installed, run `python check_duel.py http://127.0.0.1:8784/` from another terminal. The two recordings in `docs` are copies of the [credited test signals](relay/SOURCES.md).

## Original experiment

Can a browser agent steer with the screen hidden? **Abyss Relay** puts a submarine through 12 gates. The pilot hears two overlapping test signals. A 1 kHz beacon marks the next gate, a louder 440 Hz vent draws it off course, and a cross-current pushes it sideways.

![Silent Chromium replay showing a submarine steering toward the quieter green beacon](evidence/relay.gif)

[Run report and first course trace](evidence/relay.json) · [Pilot](pilot.py) · [Game](relay/game.js) · [Public-domain recording credits](relay/SOURCES.md)

| Hidden Chromium run | Gates cleared across 12 courses |
| --- | ---: |
| Compare stereo levels at 1 kHz | **144 / 144** |
| Follow the louder channel overall | 3 / 144 |
| Mix down to mono first | 28 / 144 |

Each course has nine lanes. Reach the exact gate lane in four turns. A current moves the sub one lane after the second turn. Every new gate is at most three lanes from the previous one, so a perfect run is possible. Two development courses used seeds 12–13. We froze the pilot and test range at `d1b4192` before running seeds 81001–81012. All three policies got the same courses. The mono pilot always holds its lane because both channels are identical.

Chromium mixes two existing recordings through Web Audio stereo panners. The canvas stays hidden and never draws during evaluation. The referee sends [the pilot process](pilot.py) only 120 ms of stereo PCM16 per turn on stdin. It gets one integer back, presses a real arrow key through Playwright, and reads the score after the finish. The pilot has no page handle, screenshots, game coordinates, course seed or score feedback. Process separation makes this interface auditable but isn't a security sandbox.

The GIF is a silent spectator replay of the first course. The recorder checks all 48 moves and resulting positions against the hidden run. Playback timing and interpolation are for presentation. This game tests a known frequency and reliable stereo panning with discrete turns. It doesn't measure reaction time or performance on unfamiliar game audio. The game uses Playwright. The separate synth experiment below also runs through the NOCA controller.

### Run the race

Use Python 3.10+ and a fresh output directory. The recordings are included. FFmpeg is needed only for the GIF here.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest
python race.py --out runs/relay
python race.py --demo --out runs/replay
```

To play yourself, run `python -m http.server 8090 --bind 127.0.0.1 --directory relay` and open [the local game](http://127.0.0.1:8090). Start at low volume with stereo headphones, enable sound, then hide the view. Press **←** or **→** toward the higher tone. Press **↓** to stay put when it's centered. Reveal the view after 48 moves to check your score.

## Tuning a browser synth by ear

Can a browser agent tune a synth using only the sound that comes back after each click?

[Hear the NOCA run](evidence/noca/sequence.wav) · [Reference](evidence/noca/reference.wav) · [Starting patch](evidence/noca/start.wav) · [Final patch](evidence/noca/final.wav)

The first NOCA run started 22 semitones low with the wrong waveform and gain. The agent reached the target in 15 adjustments. Try the controls yourself by opening [synth.html](synth.html) locally in a browser. Start at low volume.

![Recorded browser evaluation showing the aligned oscillator traces](evidence/playwright/match.png)

## Real test signals

The original controller could measure a 1,000 Hz test tone but could only move to the next semitone. It alternated between 987.77 and 1046.50 Hz until it ran out of moves. The updated controller types a relative pitch and level correction into the synth. It can also automate slow changes in gain and frequency.

![Side-by-side measured frequency traces from the first 1000 Hz trial](evidence/trace.svg)

| Wikimedia Commons test signals | Semitone and fixed gain | Continuous trim |
|---|---:|---:|
| Four files used during development | 0/12 | 12/12 |
| Six additional files first decoded after freezing the policy | 0/18 | 18/18 |

[Fixed-step results](evidence/discrete.json) · [Fine-control results](evidence/frozen.json) · [Frozen signal list](https://github.com/archit15singh/noca-ears/blob/729351e/signals.json)

These are Chromium runs with Playwright, three matched starts per file, seed 84. Both conditions use exactly the first half-second, decoded to mono at 48 kHz without gain normalization. We compare the whole system, including the instrument's new control range. The original maximum gain was too low for these files. The holdout contains six unplayed files with known nominal frequencies, including repeats of 100 and 500 Hz. This is a narrow sine-signal test. Its worst fine-control error was 2.6121% on the second 500 Hz source.

A [live NOCA browser run](evidence/live.json) repeated the first start on all ten signals and passed 10/10, including all six holdouts. It used the same external policy and instrument through the standalone controller.

A scalar pitch and level trim alone left about 5.74% spectral error on the first 1,000 Hz file. Its level and instantaneous frequency fluctuate. For near-sine targets, the policy now shifts the carrier to zero frequency and measures its slow variation below 90 Hz or 45% of the carrier, whichever is lower. When variation is large enough, it sends 125 gain and frequency-offset pairs together with the trim. These are automation parameters sampled every 4 ms. Each trim counts as one adjustment, including any automation. The synth generates the oscillator output independently. The final score uses the same 3% spectral threshold as before.

### What breaks beyond sine waves?

[Fourteen more Commons recordings](challenge.json) include triangle, square and sawtooth waves, beating tone pairs and pink noise. The first four informed development. The other ten were selected by description and first measured after commit `35779cf` froze the policy. After freezing, we added a 10 ms decode margin to work around FFmpeg returning 23,984 samples on one file. Both policies still receive exactly the first 24,000 samples.

| Playwright trials | [Previous fine controls](evidence/before.json) | [Deep dip tracking](evidence/after.json) |
| --- | ---: | ---: |
| Four development files | 3/12 | 6/12 |
| Ten fresh files | 6/30 | 12/30 |
| Total | 9/42 | 18/42 |

Nearby frequencies can cancel, briefly driving the envelope close to zero. The old controller discarded automation whenever gain dipped below 20%. The new one reflects the demodulated signal at both ends before filtering and measures phase changes up to half a turn per 4 ms step. On the first start for [440 and 441 Hz](https://commons.wikimedia.org/wiki/File:Beats-440Hz-441Hz-(beat-frequency-1Hz)-3s.ogg), spectral error fell from 7.07% to 0.14%. The [original ten files](evidence/regression.json) still passed 30/30.

Both triangles and four of six beat examples passed all three starts. Both remaining pairs, every square wave and both sawtooths failed. The 220 Hz square reached 4.03% error on the first start, outside the 3% limit. Even a close match on the first six harmonics can miss the full spectrum. Pink noise was rejected before the browser because its strongest frequency was outside the observer's range. We count that as three scheduled misses, so each policy actually ran 39 browser trials. The three starts per file test consistency, not additional independent signals.

The [live NOCA run](evidence/challenge-live.json) matched the first Playwright start on every verdict and every reported error. Six of 14 scheduled cases passed, including four of the ten fresh files. The 220 Hz square was retried after the decoder fix. We verified the other 13 files yielded byte-identical first half-seconds under both decoder settings.

### Replay the URL benchmark

Install curl and FFmpeg alongside the Python prerequisites below. The runner fetches only the declared Commons files, saves them under `runs/signals`, records source hashes and writes JSON traces and screenshots. Compare the hashes to the reports above if a source changes. No source audio is committed for this benchmark.

```sh
python signals.py --out runs/fine
python signals.py --out runs/buttons --coarse  # exits 1 on observed misses
python plot.py runs/buttons/1000Hz/report.json runs/fine/1000Hz/report.json > runs/trace.svg
# With a running standalone controller
python signals.py --out runs/live --noca --trials 1
# Both challenge runs exit 1 on observed misses
python signals.py --challenge --legacy --out runs/before
python signals.py --challenge --out runs/after
python signals.py --challenge --only SoundBeats2.ogg --out runs/beats
python signals.py --challenge --noca --trials 1 --out runs/challenge-live
```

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

The example synthesizes a phase-shifted cosine in Python, independent of Chromium. Substitute your own PCM16, 48 kHz mono or stereo file. The observer reads its first half second. A steady single note works best. The trim control supports continuous pitch between MIDI 23 and 91, gains from −90 to 0 dB, and four oscillator types. The analyzer accepts 50–1500 Hz. Use `--coarse` for the original fixed steps and `--no-audio` to skip writing WAVs. An unreachable target can exhaust the 24-move budget. Failed matches exit nonzero.

### Drive it with NVIDIA NOCA

For the [standalone browser controller](https://github.com/NVIDIA/NOCA/tree/main/controllers/browser_controller) on this same host, start an isolated instance with Chromium, TLS and token authentication. Export the controller's `NOCA_SERVICE_TLS_CA_FILE` and `NOCA_SERVICE_AUTH_TOKEN_FILE` paths in the client shell. The controller must accept HTTPS at localhost port 8001 and reach the loopback instrument. Use a private test profile. Never commit service files.

```sh
python run.py --noca --seed 84 --trials 3 --out runs/noca
```

The [adapter](noca.py) obtains fresh button indices for each click and cleans up the session. NOCA handles browser interaction. This independent project supplies its own deterministic signal-processing policy and does not evaluate NVIDIA's native planner.

## Original measured runs at 6e59f23

| Browser driver | Reference | Passed | Adjustments | Evidence |
| --- | --- | ---: | ---: | --- |
| Playwright Chromium | Randomized browser tones | 20/20 | 139 | [Report](evidence/playwright/report.json) |
| NOCA browser controller | Randomized browser tones | 3/3 | 28 | [Report](evidence/noca/report.json) · [Screenshot](evidence/noca/match.jpg) |
| Playwright Chromium | One external A4, four starting patches | 4/4 | 28 | [Report](evidence/external/report.json) · [Audio](evidence/external/sequence.wav) |

Each internal target and start is sampled from MIDI 48–72, four waveforms and seven gains. The test harness knows the parameters. The policy receives only PCM via its click callback. Playback uses the same deterministic oscillator for internal targets and candidates. These small, clean experiments don't establish performance on speech, polyphonic music or arbitrary desktop apps.

## Where the audio comes from

Each UI click renders 24,000 float samples in Chromium's Web Audio OfflineAudioContext. The instrument sends those samples to an ephemeral loopback server. This is an instrumented output tap, with no system-wide audio capture. The separate WAV reader works with recordings from other applications.

[ears.py](ears.py) estimates fundamental frequency by interpolating a windowed FFT peak, compares relative harmonics 2–6, and measures RMS level. The coarse agent adjusts pitch first, cycles waveforms and then corrects gain. The coarse controller stops within 5 cents, harmonic distance 0.035 and 0.25 dB. External files default to continuous trim with tighter limits of 0.03 cents and 0.04 dB and the same harmonic threshold.

An independent check compares the raw final waveform to the target before WAV encoding. Internal peak absolute error must be below 0.00001. For external files, phase can differ, so the relative L2 error of Hann-windowed magnitude spectra must be below 3%. A non-match remains a failure even if the policy stopped.

To reuse the controller, import `ears.match` (use `policy=ears.fine_decide` for external targets with Trim support) and supply a callback taking a button label and returning fresh mono 48 kHz samples. For another control vocabulary, use `ears.hear` directly and map the errors to your own actions. See [run.py](run.py) for both browser adapters and the evaluation protocol.
