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


def match(listen, limit=24):
    """listen(button_label) must click the UI and return one mono PCM block."""
    reference = hear(listen('Reference'))
    trace = []
    action = 'Sample'
    for _ in range(limit + 1):
        note = hear(listen(action))
        trace.append(dict(action=action, **note.summary(),
                          errors=np.round(errors(reference, note), 4).tolist()))
        action = decide(reference, note)
        if action is None:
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
