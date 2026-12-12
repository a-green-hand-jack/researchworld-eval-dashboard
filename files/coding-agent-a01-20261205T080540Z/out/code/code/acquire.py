"""Fetch and verify three small public, versioned score files (no credentials)."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def ensure_inputs(download=False):
    sources = json.loads((ROOT / 'data_sources.json').read_text())
    for rel, rec in sources.items():
        path = ROOT / rel
        if not path.is_file():
            if not download:
                raise FileNotFoundError(f'{rel}; run python code/acquire.py')
            path.parent.mkdir(exist_ok=True, parents=True)
            tmp = path.with_suffix('.download')
            try:
                subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location',
                                '--retry', '2', '--max-time', '60', rec['url'], '-o', str(tmp)], check=True)
                if hashlib.sha256(tmp.read_bytes()).hexdigest() != rec['sha256']:
                    raise ValueError(f'Wrong checksum downloading {rel}')
                tmp.rename(path)
            finally:
                tmp.unlink(missing_ok=True)
        if hashlib.sha256(path.read_bytes()).hexdigest() != rec['sha256']:
            raise ValueError(f'Wrong checksum for {rel}; move it aside and reacquire')
    return sources


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name, info in ensure_inputs(download=not args.check).items():
        print(f"{info['sha256']}  {name}")
