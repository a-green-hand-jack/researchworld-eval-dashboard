"""Acquire only the official public summary files used, checking pinned hashes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen

HELM = 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0'
OLL_REV = '9c09a7cae43334062a82cb164f2ef255013dafa2'
SOURCES = {
    'helm-summary.json': (HELM + '/summary.json', 'd4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e'),
    'helm-acc.json': (HELM + '/groups/json/mmlu_subjects_accuracy.json', '52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b'),
    'oll.parquet': ('https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/' + OLL_REV + '/data/train-00000-of-00001.parquet', 'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
}


def check(data: Path) -> None:
    for name, (_, expected) in SOURCES.items():
        actual = hashlib.sha256((data / name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f'Unexpected SHA-256 for {data / name}: got {actual}; expected {expected}')


def fetch(data: Path) -> None:
    data.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in SOURCES.items():
        path = data / name
        if path.exists():
            continue  # existing files are checked below; never overwrite bad inputs silently
        with urlopen(url, timeout=60) as r:
            content = r.read()
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(f'Unexpected SHA-256 at {url}')
        with tempfile.NamedTemporaryFile(dir=data, delete=False) as stream:
            stream.write(content)
        Path(stream.name).replace(path)
    check(data)
    print(json.dumps({k: dict(url=url, sha256=sha) for k, (url, sha) in SOURCES.items()}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=Path('data'))
    fetch(p.parse_args().data)
