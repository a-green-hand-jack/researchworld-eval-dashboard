#!/usr/bin/env python3
"""Package data, per-case replays, audits, result inputs, and hashes for delivery.

The OLL snapshot does not declare a data license. OLL case files include numeric
predictions plus the full source-case keys, but do not republish source truths.
Use restore_oll.py and the pinned source to join those keys back to their truths.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import pandas as pd
import pyarrow.parquet as pq

from synthetic import check


def filehash(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def package(data,runs,summary,audits,out):
    results,dataout,cases=(out/f for f in ('results','data','cases'))
    for p in (results,dataout,cases): p.mkdir(parents=True,exist_ok=True)
    for src in summary.iterdir():
        if src.is_file(): shutil.copyfile(src,results/src.name)
    shutil.copyfile(data/'planning.json',results/'planning.json')
    check().to_csv(results/'synthetic.csv',index=False)
    for key in ['provenance.json','mteb-tasks-census.csv','mteb-protocol-census.csv',
        'mteb-snapshot-census.csv','mteb-roster-snapshot-audit.csv','mteb-tasks.csv','mteb-rows.csv',
        'mteb-lineage-edges.csv','oll-tasks.csv','oll-rows.csv','oll-lineage-edges.csv',
        'mteb-selected-scores.parquet','mteb-matrix-audit.parquet']:
        shutil.copyfile(data/key,dataout/key)
    attr=[]
    for dataset in ('mteb','oll'):
        d=pd.read_csv(data/f'{dataset}-rows.csv')
        for r,n in d.cohort_reason.value_counts().items():
            attr.append(dict(dataset=dataset,stage='processed source row decision',decision=r,n=n))
    json_counts=json.loads((data/'provenance.json').read_text())['mteb']
    for k,v in json_counts.items():
        attr.append(dict(dataset='mteb',stage='archive file / model counts',decision=k,n=v))
    pd.DataFrame(attr).to_csv(results/'attrition.csv',index=False)
    for p in audits.iterdir():
        if p.is_file(): shutil.copyfile(p,dataout/f'audit-{p.name}')
    for loc in sorted(runs.rglob('manifest.json')):
        root=loc.parent
        rel=root.relative_to(runs)
        dest=cases/rel
        dest.mkdir(parents=True,exist_ok=True)
        for f in sorted(root.iterdir()):
            if rel.parts[1]=='oll' and f.name=='cases.parquet':
                p=pq.ParquetFile(f)
                cols=[c for c in p.schema_arrow.names if c!='truth']
                with pq.ParquetWriter(dest/f.name,p.schema_arrow.remove(p.schema_arrow.get_field_index('truth')),
                                      compression='zstd',compression_level=5) as w:
                    for batch in p.iter_batches(columns=cols,batch_size=200_000): w.write_batch(batch)
            elif f.is_file():
                shutil.copyfile(f,dest/f.name)
    assets=[]
    for p in sorted(out.rglob('*')):
        if p.is_file() and p.relative_to(out).parts[0] in ('data','cases','results'):
            assets.append(dict(path=str(p.relative_to(out)),sha256=filehash(p),bytes=p.stat().st_size))
    (out/'artifact_manifest.json').write_text(json.dumps(assets,indent=2)+'\n')
    print(f'Delivered {len(assets)} artifacts; {sum(a["bytes"] for a in assets):,} bytes (before Git/LFS storage)')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for key in ('data','runs','summary','audits','out'):
        ap.add_argument('--'+key,type=Path,required=True)
    a=ap.parse_args();package(a.data,a.runs,a.summary,a.audits,a.out)
