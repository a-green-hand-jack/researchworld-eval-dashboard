"""Rebuild the analysis from pinned inputs and compare every scientific export byte."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from panel import PLAN, digest


HERE = Path(__file__).resolve().parent


def compare(a,b):
    a_paths={p.relative_to(a) for p in a.rglob('*') if p.is_file()}
    b_paths={p.relative_to(b) for p in b.rglob('*') if p.is_file()}
    assert a_paths==b_paths, ('inventory mismatch', sorted(a_paths-b_paths), sorted(b_paths-a_paths))
    fail=[p for p in sorted(a_paths) if digest(a/p)!=digest(b/p)]
    assert not fail, ('digest mismatch', fail)
    print(f'Exact replay: {len(a_paths)} matching files with no missing or extra paths.',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--compare',type=Path,help='check exact path and SHA-256 parity with this published result tree')
    p.add_argument('--skip-independent-checks',action='store_true',help='rebuild results without running independent checks')
    a=p.parse_args()
    cache,out=a.cache.resolve(),a.out.resolve()
    if a.compare and a.compare.resolve()==out:
        raise SystemExit('--out and --compare must be different trees')
    # Require a clean replay tree, to avoid accepting stale scientific artifacts.
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f'{out} is not empty; use a clean path for full replay')
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    def run(script,*args):
        subprocess.run([sys.executable,'-u',str(HERE/script),*map(str,args)],cwd=HERE,env=env,check=True)
    run('source.py','--cache',cache)
    if not a.skip_independent_checks:
        run('test_solvers.py')
    for board in PLAN['primary']:
        args=('--cache',cache,'--out',out,'--board',board)
        verify=[] if a.skip_independent_checks else ['--verify']
        run('run_panels.py',*args,*verify)
        run('control.py',*args)
        if not a.skip_independent_checks:
            run('verify_control.py','--out',out,'--board',board)
        run('precision.py',*args)
    run('scenarios.py','--out',out)
    if a.compare:
        compare(a.compare.resolve(),out)


if __name__=='__main__':
    main()
