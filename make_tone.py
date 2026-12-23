"""Generate an independent, phase-shifted A4 with an ordinary Python oscillator."""
import math
import struct
import wave

with wave.open('a4.wav', 'wb') as w:
    w.setparams((1, 2, 48000, 0, 'NONE', 'NONE'))
    samples = [round(32767*.1*math.cos(2*math.pi*440*i/48000)) for i in range(24000)]
    w.writeframes(struct.pack('<24000h', *samples))
