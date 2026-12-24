"""Listen to single musical notes. All observations come from PCM."""
from dataclasses import dataclass, asdict
import math
import numpy as np


@dataclass(frozen=True)
class Note:
    hz: float
    db: float
    shape: tuple

    def summary(self):
        return {k: np.round(v, 4).tolist() for k, v in asdict(self).items()}


def hear(samples, rate=48000):
    """Observe a mono block. Assumes a steady tone with dominant fundamental."""
    x = np.asarray(samples, dtype=float)
    if x.ndim != 1 or len(x) < rate / 10 or not np.all(np.isfinite(x)):
        raise ValueError('Expected at least 100 ms of finite mono PCM')
    x = x - x.mean()
    rms = math.sqrt(np.mean(x**2))
    if rms < 1e-6:
        raise ValueError('Silence')
    n = 4 * len(x)
    fft = abs(np.fft.rfft(x * np.hanning(len(x)), n=n))
    i = int(fft.argmax())
    if not 50 <= i * rate / n <= 1500:
        raise ValueError('Dominant frequency outside 50–1500 Hz')
    left, mid, right = np.log(fft[i-1:i+2] + 1e-15)
    peak = i + .5 * (left - right) / (left - 2 * mid + right)
    harmonics = tuple(float(fft[round(peak * k)] / fft[i]) for k in range(2, 7))
    return Note(peak * rate / n, 20 * math.log10(rms), harmonics)


def errors(ref, current):
    return (1200 * math.log2(ref.hz / current.hz),
            math.dist(ref.shape, current.shape), ref.db - current.db)


def decide(ref, current):
    cents, shape, level = errors(ref, current)
    if abs(cents) > 5:
        step = 5 if abs(cents) > 450 else 1
        return f'Pitch {"up" if cents > 0 else "down"} {step}'
    if shape > .035:
        return 'Next wave'
    if abs(level) > .25:
        return 'Louder' if level > 0 else 'Softer'
    return None


def fine_decide(ref, current):
    """Relative correction in cents and dB for arbitrary steady external tones."""
    cents, shape, level = errors(ref, current)
    if shape > .035:
        return 'Next wave'
    if abs(cents) > .03 or abs(level) > .04:
        return f'Trim {cents:.4f},{level:.4f}'
    return None


def modulation(samples, ref, *, legacy=False):
    """Describe slow AM and FM as relative gain and detune control points."""
    if np.linalg.norm(ref.shape) > .02:
        return ''
    t = np.arange(len(samples))/48000
    baseband = 2*np.asarray(samples) * np.exp(-2j*np.pi*ref.hz*t)
    freq = np.fft.fftfreq(len(samples), 1/48000)
    filtered = np.fft.ifft(np.fft.fft(baseband)*(abs(freq) <= min(90, ref.hz*.45)))
    # 4 ms knots. Include one final knot to cover the end of the note.
    knots = np.r_[filtered[::192], filtered[-1]]
    level = np.abs(knots)
    gain = level / np.sqrt(np.mean(level**2))
    phase = np.unwrap(np.angle(knots))
    shift = np.diff(phase)/(2*np.pi*.004)
    if np.std(gain[5:-5]) < .015 and np.std(phase[5:-5]) < .015:
        return ''
    if not legacy and np.min(gain) < .2:
        # Two nearby tones can cancel and flip phase. Reflect the demodulated
        # signal to avoid introducing a discontinuity across the two edges.
        extended = np.pad(baseband, 4800, mode='reflect')
        bins = np.fft.fftfreq(len(extended), 1/48000)
        smooth = np.fft.ifft(np.fft.fft(extended)*(abs(bins) <= min(90, ref.hz*.45)))
        envelope = smooth[4800:-4800]
        knots = np.r_[envelope[::192], envelope[-1]]
        gain = abs(knots)/np.sqrt(np.mean(abs(envelope)**2))
        # Phase advances by up to half a turn per 4 ms near a null.
        shift = np.angle(knots[1:]*knots[:-1].conj())/(2*np.pi*.004)
    elif np.min(gain) < .2 or abs(shift).max() > ref.hz*.25:
        return ''
    if np.max(gain) > 2:
        return ''
    return ',' + ','.join(f'{g:.4f},{d:.3f}' for g, d in zip(gain[:-1], shift))


def match(listen, limit=24, policy=decide, *, legacy=False):
    """listen(button_label) must click the UI and return one mono PCM block."""
    samples = listen('Reference')
    reference = hear(samples)
    curve = modulation(samples, reference, legacy=legacy) if policy is fine_decide else ''
    trace = []
    action = 'Sample'
    for _ in range(limit + 1):
        note = hear(listen(action))
        trace.append(dict(action=action, **note.summary(),
                          errors=np.round(errors(reference, note), 4).tolist()))
        action = policy(reference, note)
        if curve and action != 'Next wave':
            action = (action or 'Trim 0,0') + curve
            curve = ''
        elif action is None:
            break
    return dict(target=reference.summary(), trace=trace, matched=action is None)


def read_wav(path):
    """Read the first half second of mono or stereo 48 kHz, signed PCM16."""
    import wave
    with wave.open(str(path), 'rb') as w:
        if (w.getframerate() != 48000 or w.getsampwidth() != 2
                or w.getnchannels() not in (1, 2) or w.getnframes() < 24000):
            raise ValueError('Need 0.5 s or longer 48 kHz mono or stereo PCM16 WAV')
        frames = np.frombuffer(w.readframes(24000), dtype='<i2')
        return frames.reshape(-1, w.getnchannels()).mean(axis=1)/32768


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser(description='Analyze a steady tone in a local WAV')
    parser.add_argument('wav')
    print(json.dumps(hear(read_wav(parser.parse_args().wav)).summary(), indent=2))
