"""Draw a measured before/after trace from the same initial oscillator."""
from pathlib import Path
import json
import sys

def trial(path):
    return json.loads(Path(path).read_text())['trials'][0]


def plot(coarse, fine):
    assert coarse['start'] == fine['start']
    assert coarse['observation']['target'] == fine['observation']['target']
    target = fine['observation']['target']
    pieces = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="490" viewBox="0 0 1120 490">',
              '<rect width="1120" height="490" fill="#10161c" rx="18"/>',
              '<g font-family="system-ui, sans-serif">']
    def label(x,y,s,size=16,color='#b1c0d0'):
        pieces.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{s}</text>')
    label(40,45,'NOCA   /   EARS      +      EXTERNAL TEST SIGNAL',16,'#c4ff85')
    label(40,94,f'Chasing {target["hz"]:.2f} Hz',37,'#fff')
    label(660,82,'One start  /  Two controllers  /  Same scoring rule')
    for j,(row,color,name) in enumerate([(coarse,'#ff977b','Semitone buttons'),(fine,'#c4ff85','Continuous trim')]):
        x=40+540*j
        trace=row['observation']['trace']
        label(x,147,name,23,'#fff')
        err=row['spectral_error']
        label(x,184,f'{len(trace)-1} moves   •   {100*err:.2f}% spectral error',17,color)
        for freq in [500,750,1000]:
            y=391-(freq-500)*.32
            label(x,y+5,f'{freq}',14)
            pieces.append(f'<path d="M{x+52},{y}h416" stroke="#354250"/>')
        points=[]
        for i,item in enumerate(trace):
            cx=x+52+i*416/(len(trace)-1)
            cy=391-(item['hz']-500)*.32
            points.append(f'{cx:.1f},{cy:.1f}')
            pieces.append(f'<circle cx="{cx}" cy="{cy}" r="3.6" fill="{color}"/>')
        pieces.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>')
        label(x+52,435,'Start',14)
        label(x+375,435,f'{trace[-1]["hz"]:.2f} Hz',16,color)
    return '\n'.join(pieces+['</g></svg>',''])


if __name__ == '__main__':
    print(plot(trial(sys.argv[1]), trial(sys.argv[2])), end='')
