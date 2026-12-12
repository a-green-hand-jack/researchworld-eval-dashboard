"""Replay all score observations and reducers from the pinned public cache."""
from argparse import ArgumentParser
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from .sources import dump


PARTITIONS = ('helm-design','helm-loo','hf-design','hf-loo','hf-linked')


def stages(cache,out,fetch):
    source = ['--cache',str(cache)]
    prim = ['--primary',str(out/'primary')]
    if fetch:
        yield 'sources', source
        yield 'linked_hf', [*source,'--fetch']
    yield 'validate', []
    yield 'census', [*source,'--out',str(out/'primary')]
    yield 'check_export', ['--results',str(out/'primary')]
    yield 'grid_visibility', prim
    yield 'mechanism', [*source,*prim,'--out',str(out/'mechanism')]
    yield 'borda', [*source,*prim,'--out',str(out/'controls')]
    yield 'random_control', [*source,*prim,'--out',str(out/'controls')]
    yield 'linked_hf', [*source,'--out',str(out/'linkage')]
    for name in PARTITIONS:
        yield 'sensitivity', [*source,*prim,'--out',str(out/'sensitivity'),'--partition',name]
    yield 'reduce_aux', ['--results',str(out)]


def compare(out, ref):
    paths = {q.relative_to(ref) for q in ref.rglob('*') if q.is_file()}
    observed = {q.relative_to(out) for q in out.rglob('*') if q.is_file()}
    assert paths == observed, (paths-observed,observed-paths)
    mismatches = [str(p) for p in sorted(paths) if (ref/p).read_bytes()!=(out/p).read_bytes()]
    if mismatches:
        raise AssertionError(f'{len(mismatches)} regenerated output files differ (compare decoded artifacts if compression differs): {mismatches[:8]}')
    print(f'All {len(paths)} regenerated results files byte-identical to {ref}')


if __name__=='__main__':
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--fetch',action='store_true',help='Acquire score objects and pinned git tree before replay')
    ap.add_argument('--compare',type=Path,help='Check exact bytes against reference analysis/results')
    a=ap.parse_args()
    if a.out.is_dir() and any(a.out.iterdir()):
        ap.error('--out must be new or empty; comparison never mutates reference results')
    if a.out.resolve()==a.cache.resolve() or a.out.resolve() in a.cache.resolve().parents:
        ap.error('--out must not contain the cache')
    env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    t0=perf_counter()
    for mod,args in stages(a.cache,a.out,a.fetch):
        t=perf_counter()
        command=[sys.executable,'-m',f'audit.{mod}',*args]
        print('+',' '.join(command),flush=True)
        subprocess.run(command,check=True,env=env)
        print(f'{mod} elapsed={perf_counter()-t:.2f}s',flush=True)
    if a.compare:
        compare(a.out,a.compare)
    print(f'Total replay elapsed={perf_counter()-t0:.2f}s',flush=True)
