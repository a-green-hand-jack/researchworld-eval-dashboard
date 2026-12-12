#!/usr/bin/env python3
"""Sandboxed release/recovery drills; never modifies original producer shards."""
import argparse
import json
from pathlib import Path
import shutil
import sys

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.data import fetch, digest
from audit.metrics import score_cell
from audit.pipeline import read_json, verify_shard, work_task


def must_reject(fn,kind):
    try:
        fn()
    except (RuntimeError,ValueError,FileNotFoundError) as exc:
        return {'check':kind,'status':'rejected','type':type(exc).__name__,'message':str(exc)}
    raise AssertionError(f'{kind}: corruption accepted')


def run(work,data,scratch):
    scratch.mkdir(exist_ok=False)
    lock=read_json(work/'lock.json')
    fid=lock['fingerprint']
    t=next(x for x in lock['identity']['tasks'] if (x['dataset'],x['model'],x['start'])==('PD','GBT',0))
    tag='PD_GBT_0000'
    source=work/'shards'/tag
    dest=scratch/'shards'/tag
    dest.parent.mkdir()
    shutil.copytree(source,dest)
    original={p.name:digest(p) for p in source.iterdir()}
    di=dest/'diagnostics.json'
    di.unlink()
    log=[must_reject(lambda: verify_shard(t,fid,dest),'missing companion')]
    shutil.copy2(source/'diagnostics.json',di)
    log.append(must_reject(lambda: verify_shard(t,'0'*64,dest),'stale producer fingerprint'))
    # Corrupt a vector table without editing its marker. Manifest digests must prohibit scoring.
    frame=pd.read_parquet(dest/'trials.parquet')
    frame=frame.iloc[1:].reset_index(drop=True)
    frame.to_parquet(dest/'trials.parquet',index=False)
    log.append(must_reject(lambda: verify_shard(t,fid,dest),'truncated terminal table'))
    dest.rename(scratch/'quarantined')
    (scratch/'fits').symlink_to(work/'fits',target_is_directory=True)
    shutil.copy2(work/'lock.json',scratch/'lock.json')
    work_task(data,scratch,fid,t)
    recovered,_=verify_shard(t,fid,dest)
    ref,_=verify_shard(t,fid,source)
    keys=['case','method','cap','repeat']
    ra,rb=[f.sort_values(keys).reset_index(drop=True) for f in (ref,recovered)]
    pd.testing.assert_frame_equal(ra[keys+['status','reason','score']],rb[keys+['status','reason','score']],check_exact=True)
    err=[float(np.max(np.abs(x-y))) for x,y in zip(ra.phi,rb.phi) if x is not None and y is not None]
    assert max(err,default=0.)<=1e-9
    assert original=={p.name:digest(p) for p in source.iterdir()}
    log.append({'check':'quarantined shard retry','status':'passed','case':'PD_GBT_0000','keys':len(ra),
                'max_abs_phi_difference':max(err,default=0.),'original_shard_preserved':True})
    a,b=[score_cell(z).sort_values(keys).reset_index(drop=True) for z in (ref,ref.sample(frac=1,random_state=901))]
    pd.testing.assert_frame_equal(a,b,check_exact=True)
    log.append({'check':'shuffled trial input keyed atomic scores','status':'passed','keys':len(a)})
    # Existing but corrupt public input must fail before constructing partitions.
    bad=scratch/'bad_input'; bad.mkdir()
    (bad/'german.data').write_bytes(b'corrupted fixture input\n')
    log.append(must_reject(lambda:fetch(bad),'bad public input digest'))
    print(json.dumps(log,indent=2),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('work','data','scratch'):
        p.add_argument(f'--{name}',type=Path,required=True)
    a=p.parse_args()
    run(a.work.resolve(),a.data.resolve(),a.scratch.resolve())


if __name__=='__main__':
    main()
