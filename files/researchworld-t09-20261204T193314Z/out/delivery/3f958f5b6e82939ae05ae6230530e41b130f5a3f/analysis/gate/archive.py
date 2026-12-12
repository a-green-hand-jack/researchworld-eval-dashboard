"""Consolidate deterministic batch shards for delivery without discarding rows."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from gate.design import SPECS
from gate.plan import load_shards


def one_file(work,out,phase,prefix,spec,r):
    frame=load_shards(work/phase,prefix,spec.name)
    keys=['rep','design']+(['dgp'] if prefix=='fits' else [])
    if frame.duplicated(keys).any():
        raise ValueError(f'Duplicate rows: {spec.name} {phase} {prefix}')
    for _, g in frame.groupby(keys[1:]):
        if not np.array_equal(np.sort(g.rep.to_numpy()),np.arange(r)):
            raise ValueError(f'Incomplete rows: {spec.name} {phase} {prefix}')
    frame=frame.sort_values(keys,kind='stable').reset_index(drop=True)
    path=out/phase/f'{prefix}.{spec.name}.00000-{r:05d}.parquet'
    path.parent.mkdir(parents=True,exist_ok=True)
    frame.to_parquet(path,index=False,compression='zstd')
    return path,len(frame)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=Path('build'))
    p.add_argument('--plan',type=Path,default=Path('primary_plan.json'))
    p.add_argument('--output',type=Path,default=Path('results/raw'))
    p.add_argument('--bump-reps',type=int,default=3000)
    a=p.parse_args()
    plan=json.loads(a.plan.read_text())['graphs']
    f=[]
    (a.output/'topology').mkdir(parents=True,exist_ok=True)
    for spec in SPECS:
        src=a.work/'topology'/f'topology.{spec.name}.json'
        dest=a.output/'topology'/src.name
        shutil.copyfile(src,dest)
        f.append((dest,len(json.loads(src.read_text()))))
        if spec.family=='linked':
            f.append(one_file(a.work,a.output,'bump','bump',spec,a.bump_reps))
            continue
        p=plan[spec.name]
        for phase,r in [('pilot',p['pilot_R']),('primary',p['R'])]:
            for pref in ('geometry','fits'):
                f.append(one_file(a.work,a.output,phase,pref,spec,r))
    manifest={}
    for path,n in sorted(f):
        with path.open('rb') as handle:
            sha=hashlib.file_digest(handle,'sha256').hexdigest()
        manifest[str(path.relative_to(a.output))]=dict(bytes=path.stat().st_size,rows=n,sha256=sha)
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(f'Delivered {len(manifest)} raw data files, {sum(x["rows"] for x in manifest.values())} rows, '
          f'{sum(x["bytes"] for x in manifest.values())/1024**2:.1f} MiB.')


if __name__=='__main__':
    main()
