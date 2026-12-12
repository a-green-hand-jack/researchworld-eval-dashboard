"""Frozen cohorts, provenance, and reproducible ordered audits."""
import argparse
import hashlib
from pathlib import Path
import subprocess

import numpy as np


PUBLIC = {
    'forest': (1, 1596, '1Vqi1wSmVnWh_2lLQuDwrhkGcipvoWBc0',
               '9708f3be14850a55d03f88dad235c87b4a3b6c6e8cb81173cc580de8f7386ade'),
    'galaxies': (2, 16743, '1pDLQesPhbH5fSZW1m4aWC-wnJWnp1rGV',
                 '7be1d40a049f524fc51e150281541359a47c5eca80343dfac5b1c457fd7eae99'),
}
# cohort ID, M0, M1, FN, FP
SYNTHETIC = {
    'perfect': (101, 256, 256, 0, 0),
    'near_balanced': (102, 256, 256, 2, 2),
    'near_one_way': (103, 256, 256, 4, 0),
    'near_rare': (104, 496, 16, 2, 2),
    'moderate': (105, 256, 256, 32, 32),
    'uninformative': (106, 256, 256, 128, 128),
    'reversed': (107, 256, 256, 232, 232),
}
N_PUBLIC = (16, 32, 64, 128)
N_SYNTHETIC = (16, 64, 128)
SEED = 20261204
ALPHA = 0.05


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fetch(root):
    root.mkdir(parents=True, exist_ok=True)
    for name, (_, _, drive_id, sha) in PUBLIC.items():
        path = root / f'{name}.npz'
        if not path.exists() or digest(path) != sha:
            pending = root / f'{name}.download'
            url = f'https://drive.google.com/uc?export=download&id={drive_id}'
            subprocess.run(['curl', '--fail', '--location', '--retry', '3',
                            '--silent', '--show-error', url, '-o', pending], check=True)
            if digest(pending) != sha:
                raise ValueError(f'pinned SHA-256 mismatch: {pending}')
            pending.replace(path)
        print(f'{name}: {sha}', flush=True)


def cohort(name, root):
    if name in PUBLIC:
        code, M, _, sha = PUBLIC[name]
        path = root / f'{name}.npz'
        if digest(path) != sha:
            raise ValueError(f'pinned SHA-256 mismatch: {path}')
        with np.load(path, allow_pickle=False) as data:
            y, score = data['Y'], data['Yhat']
        if y.shape != (M,) or score.shape != (M,) or not np.all((y == 0) | (y == 1)):
            raise ValueError(f'unexpected data schema: {path}')
        if not np.all((0 <= score) & (score <= 1)):
            raise ValueError(f'out-of-range or non-finite score: {path}')
        return code, y.astype(np.int64), score.astype(np.float64)
    code, m0, m1, fn, fp = SYNTHETIC[name]
    y = np.repeat([1, 0, 0, 1], [fn, m0 - fn, fp, m1 - fp]).astype(np.int64)
    score = np.repeat([0., 1.], [m0, m1])
    return code, y, score


def audited_rows(M, n, reps, cohort_id, phase):
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([SEED, cohort_id, n, phase])))
    rows = np.empty((reps, n), dtype=np.int32)
    for r in range(reps):
        rows[r] = rng.choice(M, size=n, replace=False, shuffle=True)
    return rows


if __name__ == '__main__':
    p = argparse.ArgumentParser(description='Fetch the two frozen data files and check their SHA-256.')
    p.add_argument('root', type=Path)
    fetch(p.parse_args().root)
