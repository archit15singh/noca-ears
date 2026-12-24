"""Download the declared Commons test signals and replay the browser evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from ears import read_wav, hear
from run import chromium, evaluate


def commons(name):
    digest = hashlib.md5(name.encode(), usedforsecurity=False).hexdigest()
    return f'https://upload.wikimedia.org/wikipedia/commons/{digest[0]}/{digest[:2]}/{name}'


def decode(name, folder):
    ogg = folder/name
    audio = folder/(name+'.wav')
    if not ogg.exists():
        temp = ogg.with_suffix('.part')
        subprocess.run(['curl', '-fsSL', '--max-time', '25', '--max-filesize', '5000000',
                        '-o', str(temp), commons(name)], check=True)
        temp.replace(ogg)
    # Decode with a margin for timestamp rounding. read_wav takes exactly 24000 samples.
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-protocol_whitelist', 'file',
                    '-f', 'ogg', '-i', str(ogg), '-t', '0.51', '-ac', '1', '-ar', '48000',
                    '-c:a', 'pcm_s16le', str(audio)], check=True)
    return read_wav(audio), hashlib.sha256(ogg.read_bytes()).hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cache', type=Path, default=Path('runs/signals'))
    parser.add_argument('--coarse', action='store_true')
    parser.add_argument('--challenge', action='store_true')
    parser.add_argument('--legacy', action='store_true', help='Previous fine controller without deep dip tracking')
    parser.add_argument('--only', help='Run one file from the manifest')
    parser.add_argument('--noca', action='store_true')
    parser.add_argument('--trials', type=int, default=3)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error('positive trial count required')
    args.cache.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=False)
    source = json.loads(Path(__file__).with_name('challenge.json' if args.challenge else 'signals.json').read_text())
    rows = []
    failed = False
    for group, names in source.items():
        for name in names:
            if args.only and name != args.only:
                continue
            row = dict(group=group, source=commons(name))
            rows.append(row)
            print(name, flush=True)
            try:
                pcm, row['sha256'] = decode(name, args.cache)
            except (subprocess.CalledProcessError, ValueError) as e:
                row['unavailable'] = type(e).__name__
                failed = True
                continue
            if args.challenge:
                row.update(legacy=args.legacy, trials=args.trials)
            try:
                hear(pcm)
            except ValueError as exc:
                row.update(rejected=str(exc), passed=[False]*args.trials)
                failed = True
                continue
            driver = chromium(False)
            if args.noca:
                from noca import controller
                driver = controller()
            folder = args.out/name[:-4]
            ok = evaluate(folder, 84, args.trials, driver, pcm, audio=False, coarse=args.coarse, legacy=args.legacy)
            failed |= not ok
            report = json.loads((folder/'report.json').read_text())
            trials = report['trials']
            row.update(driver=report['driver'], coarse=args.coarse, seed=84,
                       hz=trials[0]['observation']['target']['hz'],
                       db=trials[0]['observation']['target']['db'],
                       passed=[t['passed'] for t in trials],
                       relative_error=[round(t['spectral_error'], 6) for t in trials],
                       actions=[len(t['observation']['trace'])-1 for t in trials])
            (args.out/'summary.json').write_text(json.dumps(rows, indent=2)+'\n')
    (args.out/'summary.json').write_text(json.dumps(rows, indent=2)+'\n')
    if not rows:
        parser.error('not in manifest')
    raise SystemExit(int(failed))
