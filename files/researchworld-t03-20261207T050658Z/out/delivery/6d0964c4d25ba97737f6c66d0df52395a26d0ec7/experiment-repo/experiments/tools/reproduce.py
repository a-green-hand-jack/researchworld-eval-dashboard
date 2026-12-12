#!/usr/bin/env python3
"""Public entry point: verify and replay the frozen ledger, or regenerate from public bytes."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT/'results'
THREADS = dict.fromkeys(('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'),'1')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify_hashes(directory):
    manifest=directory/'SHA256SUMS'
    for line in manifest.read_text().splitlines():
        want,name=line.split('  ',1)
        path=directory/name
        if not path.resolve().is_relative_to(directory.resolve()) or sha(path)!=want:
            raise RuntimeError(f'Unverified release file: {path} (if Git LFS pointer, run git lfs pull)')


def run(mod,*args):
    env={**os.environ,**THREADS}
    cmd=[sys.executable,'-m',mod,*map(str,args)]
    subprocess.run(cmd,env=env,cwd=ROOT,check=True)


def replay(output):
    verify_hashes(RESULTS)
    work = output/'work'
    work.mkdir()
    with tarfile.open(RESULTS/'raw-run.tar.gz','r:gz') as t:
        for item in t:
            target=work/item.name
            if not target.resolve().is_relative_to(work.resolve()) or not (item.isfile() or item.isdir()):
                raise RuntimeError(f'Unsafe producer archive member: {item.name}')
        t.extractall(work)
    run('audit.reduce','--work',work,'--out',output/'results')
    for key in ('summary.json','terminal.csv','cases_rates.parquet','cases_agreement.parquet','cases_release.parquet','trials_scored.parquet'):
        if sha(output/'results'/key)!=sha(RESULTS/key):
            raise RuntimeError(f'Replay differs: {key}')
    print('Frozen ledger replay: all six scientific exports byte-identical.',flush=True)


def full(output,inputs,workers):
    data,work=output/'partitions',output/'work'
    run('audit.data','--fetch','--inputs',inputs,'--out',data)
    for stage in ('fit','pilot','probe'):
        run('audit.pipeline',stage,'--data',data,'--work',work,'--workers',workers)
    run('audit.probe_report','--data',data,'--work',work)
    run('audit.pipeline','lock','--data',data,'--work',work)
    run('audit.pipeline','run','--data',data,'--work',work,'--workers',workers)
    run('audit.reduce','--work',work,'--out',output/'results')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['verify','replay','full'])
    p.add_argument('--output',type=Path)
    p.add_argument('--inputs',type=Path,help='Public raw data cache; absent files fetched and digest-verified')
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    start=perf_counter()
    if a.mode=='verify':
        verify_hashes(RESULTS)
    else:
        if a.output is None:
            p.error('--output is required for replay and full')
        output=a.output.resolve()
        output.mkdir(parents=True,exist_ok=False)
        if a.mode=='replay':
            replay(output)
        else:
            full(output,a.inputs.resolve() if a.inputs else output/'inputs',a.workers)
    print(f'{a.mode}: complete in {perf_counter()-start:.2f} s',flush=True)


if __name__=='__main__':
    main()
