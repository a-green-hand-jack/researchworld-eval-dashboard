"""Run one board's planned scenarios; stop on failure and resume committed cases only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from panel import PLAN, PLAN_PATH, digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--board', required=True, choices=list(PLAN['primary']))
    p.add_argument('--slice', choices=['all','primary','sensitivity','precision','nonprecision'], default='all')
    p.add_argument('--verify', action='store_true')
    a = p.parse_args()
    sensitivity = [*PLAN['sensitivity']['both'], *PLAN['sensitivity'][a.board]]
    scenarios = {'all': ['primary', *sensitivity], 'primary':['primary'], 'sensitivity':sensitivity,
                 'precision':['precision9'], 'nonprecision':[s for s in sensitivity if s != 'precision9']}[a.slice]
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    own = Path(__file__).absolute().parent
    for s in scenarios:
        parts = ['--cache', str(a.cache.resolve()), '--out', str(a.out.resolve()), '--board', a.board, '--scenario', s]
        dest = a.out / s / a.board
        receipt = dest/'manifest.json'
        if receipt.exists():
            r = json.loads(receipt.read_text())
            assert r['plan_sha256'] == digest(PLAN_PATH)
            assert r['files'] == {f.name:digest(f) for f in dest.iterdir() if f != receipt}
        else:
            subprocess.run([sys.executable, '-u', str(own/'panel.py'), *parts], env=env, check=True)
        if a.verify:
            subprocess.run([sys.executable, '-u', str(own/'verify.py'), *parts], env=env, check=True)


if __name__ == '__main__':
    main()
