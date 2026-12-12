"""Fetch and verify the example arrays indexed by the pinned ppi-python 0.2.3 wheel."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

DATASETS = {
    'galaxies': ('1pDLQesPhbH5fSZW1m4aWC-wnJWnp1rGV', '7be1d40a049f524fc51e150281541359a47c5eca80343dfac5b1c457fd7eae99'),
    'census_healthcare': ('1RjWsnq-gMngRFRj22DvezcdCVl2MxAIX', '86b01e52488e0415c04ad0c817ebceacb20903eb3dbf419548b89559d544e535'),
    'forest': ('1Vqi1wSmVnWh_2lLQuDwrhkGcipvoWBc0', '9708f3be14850a55d03f88dad235c87b4a3b6c6e8cb81173cc580de8f7386ade'),
}


def sha256(path):
    with open(path, 'rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def pool(name, folder):
    _, expected = DATASETS[name]
    path = Path(folder) / f'{name}.npz'
    if sha256(path) != expected:
        raise ValueError(f'Checksum mismatch: {path}')
    with np.load(path, allow_pickle=False) as data:
        y = np.asarray(data['Y'], dtype=np.float64)
        s = np.asarray(data['Yhat'], dtype=np.float64)
    if (y.ndim != 1 or y.shape != s.shape or set(np.unique(y)) != {0., 1.}
            or not np.all(np.isfinite(s) & (s >= 0) & (s <= 1))):
        raise ValueError(f'Unexpected pool support: {path}')
    return y, s


def metadata(name, folder):
    y, s = pool(name, folder)
    did, digest = DATASETS[name]
    return dict(dataset=name, source_version='ppi-python==0.2.3', drive_id=did,
                source_sha256=digest, total_rows=len(y), positives=int(y.sum()),
                distinct_scores=len(np.unique(s)), score_min=float(s.min()),
                score_max=float(s.max()), eligible_rows=len(y),
                pool_sha256=hashlib.sha256(np.column_stack((y,s)).astype('<f8').tobytes()).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--verify-only', action='store_true')
    args = p.parse_args()
    args.data.mkdir(parents=True, exist_ok=True)
    for name, (did, _) in DATASETS.items():
        path = args.data / f'{name}.npz'
        if not path.exists() and not args.verify_only:
            tmp = path.with_suffix('.download')
            subprocess.run([sys.executable, '-m', 'gdown', did, '-O', str(tmp)], check=True)
            if sha256(tmp) != DATASETS[name][1]:
                raise ValueError(f'Checksum mismatch: {tmp}')
            tmp.replace(path)
        print(json.dumps(metadata(name, args.data), sort_keys=True))


if __name__ == '__main__':
    main()
