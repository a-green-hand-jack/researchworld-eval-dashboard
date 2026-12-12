"""Download only allowlisted snapshot data; preserve row and column order."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

import joblib
import numpy as np

COMMIT = '55faff496947789f94e6b5908c77cbc3e84f81ad'
BASE = f'https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/{COMMIT}/data/'
OPEN = ('arc_challenge', 'bbh', 'gpqa', 'ifeval', 'mmlu_pro', 'musr', 'openllm_math')
HELM = ('commonsense', 'gsm', 'legalbench', 'math', 'med_qa', 'mmlu')
BENCHMARKS = OPEN + HELM
FILES = ([f'scores/{b}.jbl' for b in BENCHMARKS] + [f'scores/{b}_models.jbl' for b in OPEN]
         + ['openllm_model_list.txt', 'helm_model_list.txt'])
HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()


def load_names(root, b):
    return list(joblib.load(Path(root) / f'scores/{b}_models.jbl')) if b in OPEN else None


def load(root, b):
    x = np.asarray(joblib.load(Path(root) / f'scores/{b}.jbl'))
    if x.ndim != 2 or not np.all((x == 0) | (x == 1)):
        raise ValueError(f'{b}: expected complete binary matrix; got {x.shape} {x.dtype}')
    names = load_names(root, b)
    if names is not None and (len(names) != len(x) or not all(isinstance(n, str) and n.strip() for n in names)):
        raise ValueError(f'{b}: invalid model ID vector')
    return np.ascontiguousarray(x, dtype=np.uint8), names


def acquire(root, expected):
    root = Path(root)
    for f in FILES:
        p = root / f
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            tmp = p.with_suffix('.tmp')
            with urlopen(BASE + f, timeout=120) as resp, tmp.open('wb') as out:
                while blob := resp.read(1 << 20):
                    out.write(blob)
            if expected is not None and digest(tmp) != expected[f]['sha256']:
                raise ValueError(f'{f}: downloaded SHA-256 differs from lock')
            tmp.replace(p)
    files = {f: {'sha256': digest(root / f), 'bytes': (root / f).stat().st_size} for f in FILES}
    if expected is not None and files != expected:
        raise ValueError('Snapshot checksums/sizes differ from the lock')
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--initialize-lock', action='store_true', help='Only for the initial acquisition')
    a = p.parse_args()
    lock = HERE / 'data_lock.json'
    expected = None if a.initialize_lock else json.loads(lock.read_text())['files']
    files = acquire(a.data, expected)
    stats = {}
    for b in BENCHMARKS:
        x, names = load(a.data, b)
        stats[b] = dict(rows=x.shape[0], items=x.shape[1], binary=True,
                        mapped_rows=len(names) if names else 0,
                        distinct_exact_names=len(set(names)) if names else None)
    payload = dict(snapshot=COMMIT, files=files, matrices=stats)
    if a.initialize_lock:
        if lock.exists():
            raise FileExistsError(lock)
        lock.write_text(json.dumps(payload, indent=2) + '\n')
    elif payload != json.loads(lock.read_text()):
        raise ValueError('Decoded data differ from the lock')
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    main()
