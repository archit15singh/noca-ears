"""A steering subprocess. Input is raw interleaved 48 kHz stereo PCM16 only."""
import sys

import numpy as np

FRAMES = 5760
BYTES = FRAMES*4


def steer(stereo, mode="beacon"):
    if mode == "energy":
        magnitude = np.linalg.norm(stereo, axis=0)
    else:
        if mode == "mono":
            stereo = np.repeat(stereo.mean(axis=1, keepdims=True), 2, axis=1)
        spectrum = np.fft.rfft(stereo*np.hanning(len(stereo))[:, None], axis=0)
        # 120 ms contains exactly 120 cycles of the beacon.
        magnitude = np.abs(spectrum[round(1000*len(stereo)/48000)])
    left, right = magnitude
    contrast = (right-left) / max(left+right, 1e-12)
    return int(contrast > .08) - int(contrast < -.08)


if __name__ == "__main__":
    while block := sys.stdin.buffer.read(BYTES):
        if len(block) != BYTES:
            raise ValueError("Incomplete stereo frame")
        stereo = np.frombuffer(block, dtype="<i2").reshape(-1, 2).astype(float)
        print(steer(stereo, sys.argv[1]), flush=True)
