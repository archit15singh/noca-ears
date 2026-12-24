"""Optional adapter for a local NVIDIA NOCA standalone browser controller."""
from base64 import b64decode
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import ssl
import time
from urllib.request import Request, urlopen


def resolve(state, label):
    return [int(i) for i, name in re.findall(
        r'\[(\d+)\]<button\b[^>]*>\s*([^\n]+)', state) if name.strip() == label]


@contextmanager
def controller():
    tls = ssl.create_default_context(cafile=os.environ['NOCA_SERVICE_TLS_CA_FILE'])
    token = Path(os.environ['NOCA_SERVICE_AUTH_TOKEN_FILE']).read_text().strip()
    session = {}

    def call(route, **payload):
        req = Request('https://localhost:8001/' + route,
                      json.dumps({**session, **payload}).encode(),
                      {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token})
        with urlopen(req, context=tls, timeout=45) as response:
            result = json.load(response)
        if result.get('success') is False:
            raise RuntimeError('NOCA rejected ' + route)
        return result

    current = None

    def visit(url):
        nonlocal current
        current = url
        call('navigation/go_to_url', url=url)

    def click(label):
        if label.startswith('Trim '):
            state = call('state/get_current_state')['result']
            inputs = re.findall(r'\[(\d+)\]<input\b[^>]*aria-label=Trim(?=\s|/|>)',
                                state['interactive_elements'])
            if state.get('url') != current or len(inputs) != 1:
                raise RuntimeError('Expected one Trim input on this page')
            call('interaction/input_text', index=int(inputs[0]), text=label[5:])
            label = 'Apply trim'

        for _ in range(12):
            state = call('state/get_current_state')['result']
            if state.get('url') == current:
                ids = resolve(state['interactive_elements'], label)
                if len(ids) == 1:
                    call('interaction/click_element', index=ids[0])
                    return
            time.sleep(.15)
        raise RuntimeError('Could not locate unique control: ' + label)

    def screenshot(path):
        image = b64decode(call('state/get_current_state')['screenshot'].split(',')[-1])
        path.with_suffix('.jpg' if image.startswith(b'\xff\xd8') else '.png').write_bytes(image)

    session['session_id'] = call('session/initiate')['session_id']
    try:
        yield visit, click, screenshot, 'NOCA standalone browser controller'
    finally:
        call('session/cleanup')
