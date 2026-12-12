"""Fetch only the four pinned public inputs; fail closed on any byte mismatch."""
import argparse
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

INPUTS = json.loads(Path(__file__).with_name('inputs.json').read_text())


def check(path, spec):
    if not path.is_file() or path.stat().st_size != spec['bytes']:
        raise ValueError(f'Unexpected size or missing: {path}')
    with path.open('rb') as f:
        sha = hashlib.file_digest(f, 'sha256').hexdigest()
    if sha != spec['sha256']:
        raise ValueError(f'Bad SHA-256 for {path}: {sha}')
    return sha


def verify(root):
    return {f: check(root / f, spec) for f, spec in INPUTS.items()}


def fetch(root, item):
    name, spec = item
    p = root / name
    if not p.exists():
        tmp = p.with_suffix(p.suffix + '.partial')
        try:
            subprocess.run(['curl','--fail','--silent','--show-error','--location',
                            '--retry','2','--max-time','240','-o',str(tmp),spec['url']], check=True)
            check(tmp, spec)
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)
    print(name, check(p, spec), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data', type=Path, default=Path('data'))
    ap.add_argument('--check-only', action='store_true')
    args = ap.parse_args()
    if args.check_only:
        print(json.dumps(verify(args.data), indent=2))
    else:
        args.data.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda item: fetch(args.data, item), INPUTS.items()))
