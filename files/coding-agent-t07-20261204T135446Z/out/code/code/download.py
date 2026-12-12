#!/usr/bin/env python3
"""Verify/download only the explicit dataset files from a pinned upstream commit."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
COMMIT = '55faff496947789f94e6b5908c77cbc3e84f81ad'
BASE = f'https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/{COMMIT}/'
OPEN = ('arc_challenge', 'bbh', 'gpqa', 'ifeval', 'mmlu_pro', 'musr', 'openllm_math')
HELM = ('commonsense', 'gsm', 'legalbench', 'math', 'med_qa', 'mmlu')
BENCHES = OPEN + HELM


def acquire(entry):
    digest, name = entry.split()
    dest = ROOT / 'data' / name
    if dest.is_file() and sha256(dest.read_bytes()).hexdigest() == digest:
        return name
    url = BASE + ('data/scores/' if name.endswith('.jbl') else ('' if name == 'LICENSE.txt' else 'data/')) + name
    with urllib.request.urlopen(url, timeout=120) as response:
        blob = response.read()
    if sha256(blob).hexdigest() != digest:
        raise ValueError(f'Unexpected checksum: {url}')
    dest.write_bytes(blob)
    return name


if __name__ == '__main__':
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(acquire, (ROOT / 'data/SHA256SUMS').read_text().splitlines()):
            print(name, 'verified')
