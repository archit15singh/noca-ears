"""Run the browser-in-the-loop oscillator matching evaluation."""
import argparse
import json
import random
import wave
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Queue
from threading import Thread

import numpy as np

from ears import match, read_wav, decide, fine_decide


@contextmanager
def instrument():
    pcm = Queue(maxsize=1)
    task = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, kind, data):
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == '/task':
                self.send('application/json', json.dumps(task).encode())
            elif self.path.startswith('/?run='):
                self.send('text/html; charset=utf-8', Path(__file__).with_name('synth.html').read_bytes())
            else:
                self.send_error(404)

        def do_POST(self):
            if (self.path != '/pcm' or self.headers.get('Origin') != origin
                    or self.headers.get('Content-Length') != '96000'):
                return self.send_error(400)
            data = self.rfile.read(96000)
            self.send('text/plain', b'ok')
            pcm.put_nowait(np.frombuffer(data, dtype='<f4'))

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        origin = 'http://127.0.0.1:' + str(server.server_port)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield origin, task, pcm
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def chromium(headed):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not headed, slow_mo=300 if headed else 0)
        page = browser.new_page(viewport={'width': 1100, 'height': 860})
        page.set_default_timeout(5000)

        def click(label):
            if label.startswith('Trim '):
                page.get_by_role('textbox', name='Trim').fill(label[5:])
                label = 'Apply trim'
            page.get_by_role('button', name=label, exact=True).click()

        yield page.goto, click, lambda dest: page.screenshot(path=dest, full_page=True), browser.version
        browser.close()


def write_wav(dest, samples):
    with wave.open(str(dest), 'wb') as w:
        w.setparams((1, 2, 48000, 0, 'NONE', 'NONE'))
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype('<i2').tobytes())


def evaluate(out, seed, trials, driver, external=None, *, audio=True, coarse=False, legacy=False):
    rng = random.Random(seed)
    out.mkdir(parents=True, exist_ok=False)
    report = dict(seed=seed, trials=[])
    with instrument() as (origin, task, pcm), driver as (visit, click, screenshot, version):
        report['driver'] = version
        for i in range(trials):
            def patch():
                return [rng.randint(48, 72), rng.randrange(4), rng.randrange(-28, -15, 2)]
            task.update(target=patch() if external is None else None, start=patch())
            visit(f'{origin}/?run={i}')
            recordings = []

            def listen(label):
                if label == 'Reference' and external is not None:
                    block = external
                else:
                    click(label)
                    block = pcm.get(timeout=10)
                recordings.append(block)
                return block

            result = match(listen, legacy=legacy, policy=fine_decide if external is not None and not coarse else decide)
            # Score the final PCM independently of the policy's stop decision.
            difference = np.max(np.abs(recordings[0] - recordings[-1]))
            # External files can differ in phase and have PCM16 quantization.
            # For this mode compare magnitude spectra instead of phase.
            def spectrum(x):
                return np.abs(np.fft.rfft(x*np.hanning(len(x)))) / len(x)
            spectral_error = float(np.linalg.norm(spectrum(recordings[0])-spectrum(recordings[-1]))
                                   / np.linalg.norm(spectrum(recordings[0])))
            passed = result['matched'] and (difference < 1e-5 if external is None else spectral_error < .03)
            report['trials'].append(dict(**task, observation=result,
                                         peak_error=float(difference), passed=bool(passed)))
            if external is not None:
                report['trials'][-1]['spectral_error'] = spectral_error
            print(i, task, len(recordings)-2, 'moves', 'PASS' if passed else 'FAIL', flush=True)
            if i == 0:
                screenshot(out/'match.png')
            if i == 0 and audio:
                for name, x in zip(('reference', 'start', 'final'), (recordings[0], recordings[1], recordings[-1])):
                    write_wav(out/(name+'.wav'), x)
                write_wav(out/'sequence.wav', np.concatenate([np.r_[x, np.zeros(7200)] for x in recordings]))
            (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    return all(row['passed'] for row in report['trials'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--trials', type=int, default=12)
    parser.add_argument('--out', type=Path, default=Path('runs/latest'))
    parser.add_argument('--headed', action='store_true')
    parser.add_argument('--noca', action='store_true')
    parser.add_argument('--reference', type=Path, help='48 kHz PCM16 WAV, first half second')
    parser.add_argument('--no-audio', action='store_true', help='Skip writing recordings')
    parser.add_argument('--coarse', action='store_true', help='Use the original discrete controls')
    args = parser.parse_args()
    if args.noca:
        from noca import controller
        driver = controller()
    else:
        driver = chromium(args.headed)
    if args.trials < 1:
        parser.error('trials must be positive')
    raise SystemExit(0 if evaluate(args.out, args.seed, args.trials, driver,
                                   read_wav(args.reference) if args.reference else None,
                                   audio=not args.no_audio, coarse=args.coarse) else 1)
