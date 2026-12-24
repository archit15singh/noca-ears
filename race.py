"""Run Abyss Relay in Chromium. Only the referee has browser access."""
import argparse
import base64
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright
from pilot import BYTES

ROOT = Path(__file__).resolve().parent
MODES = ('beacon', 'energy', 'mono')
KEYS = {-1: 'ArrowLeft', 0: 'ArrowDown', 1: 'ArrowRight'}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def server():
    handler = partial(Quiet, directory=str(ROOT/'relay'))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as host:
        thread = threading.Thread(target=host.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{host.server_port}/'
        finally:
            host.shutdown()
            thread.join()


@contextmanager
def pilot(mode):
    with subprocess.Popen([sys.executable, '-I', str(ROOT/'pilot.py'), mode],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        def decide(block):
            assert len(block) == BYTES
            process.stdin.write(block)
            process.stdin.flush()
            return int(process.stdout.readline())
        try:
            yield decide
        finally:
            process.stdin.close()


def play(page, url, seed, decide, frames=None):
    page.goto(f'{url}?robot&course={seed}' + ('&show' if frames else ''))
    keys = []
    for t in range(48):
        cue = page.wait_for_function('() => window.block', polling=2).json_value()
        page.evaluate('window.block = null')
        command = decide(base64.b64decode(cue, validate=True))
        keys.append(command)
        page.keyboard.press(KEYS[command])
        if frames:
            for j in range(4):
                page.evaluate('f => window.preview(f)', (j+1)/4)
                page.screenshot(path=frames/f'{4*t+j:03d}.png')
    result = page.wait_for_function('() => window.finish').json_value()
    assert [step['delta'] for step in result['log']] == keys
    assert sum(step['verdict'] is True for step in result['log']) == result['hits']
    return result


def run(out, seeds, demo):
    out.mkdir(parents=True, exist_ok=False)
    report = {'seeds': seeds, 'scores': {}, 'first_course': {}}
    with server() as url, sync_playwright() as pw, pw.chromium.launch() as browser:
        report['browser'] = browser.version
        page = browser.new_page(viewport={'width': 960, 'height': 600})
        page.set_default_timeout(5000)
        page.on('pageerror', lambda error: print(error, file=sys.stderr))
        for mode in MODES:
            with pilot(mode) as decide:
                results = [play(page, url, seed, decide) for seed in seeds]
            report['first_course'][mode] = results[0]['log']
            report['scores'][mode] = [r['hits'] for r in results]
            print(mode, sum(report['scores'][mode]), '/', 12*len(seeds), flush=True)
        if demo:
            frames = out/'frames'
            frames.mkdir()
            with pilot('beacon') as decide:
                replay = play(page, url, seeds[0], decide, frames)
            assert replay['log'] == report['first_course']['beacon']
            subprocess.run(['ffmpeg', '-v', 'error', '-framerate', '12',
                            '-i', str(frames/'%03d.png'), '-filter_complex',
                            'scale=768:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];'
                            '[b][p]paletteuse=dither=bayer:bayer_scale=4',
                            '-final_delay', '160', str(out/'relay.gif')], check=True)
    (out/'relay.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--first', type=int, default=81001)
    parser.add_argument('--courses', type=int, default=12)
    parser.add_argument('--demo', action='store_true')
    args = parser.parse_args()
    if args.courses < 1:
        parser.error('positive course count required')
    run(args.out, list(range(args.first, args.first+args.courses)), args.demo)
