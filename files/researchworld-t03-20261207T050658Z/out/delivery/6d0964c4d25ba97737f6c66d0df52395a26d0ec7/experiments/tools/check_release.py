#!/usr/bin/env python3
"""Run bundled experiment skill contracts against actual recorded access and endpoints."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.pipeline import read_json, write_json, verify_shard
from audit.reduce import terminal


def run(script,args,report):
    command=[sys.executable,str(script),*list(map(str,args))]
    p=subprocess.run(command,check=False,capture_output=True,text=True)
    try:
        result=json.loads(p.stdout)
    except json.JSONDecodeError:
        result=p.stdout
    record={'command':command,'exit':p.returncode,'stdout':result,'stderr':p.stderr}
    write_json(report,record)
    if p.returncode:
        raise RuntimeError(f'Checker failed: {report}')
    return record


def verify(work,data,skills,dest,result):
    lock=read_json(work/'lock.json')
    identity=lock['identity']
    dest.mkdir(parents=True,exist_ok=True)
    tmp=dest/'inputs'
    tmp.mkdir(exist_ok=True)
    paths=[]
    for kind in ('fits','pilot','probe'):
        paths.extend(sorted((work/kind).glob('*/access.parquet')))
    # Fit metadata records background readers, which used a subset of train.
    background=[]
    for k in sorted((work/'fits').glob('*/fit.json')):
        meta=read_json(k)
        background.extend({'split':meta['dataset'],'operation':'fit','record_id':r} for r in meta['background_rows'])
    scored,actual,pair_ids=[],[],defaultdict(set)
    for task in identity['tasks']:
        d,m,i=task['dataset'],task['model'],task['start']
        part,di=verify_shard(task,lock['fingerprint'],work/'shards'/f'{d}_{m}_{i:04}')
        scored.extend(dict(split=d,operation='score',record_id=row['record_id']) for row in di['case_scores'])
        actual.append(part)
        pair_ids[d,m].update(row['case'] for row in di['case_scores'])
    with gzip.open(data/'membership.csv.gz','rb') as a, (tmp/'membership.csv').open('wb') as b:
        shutil.copyfileobj(a,b)
    access=pd.concat([pd.read_parquet(p) for p in paths]+[pd.DataFrame(background),pd.DataFrame(scored)],ignore_index=True)
    access.to_csv(tmp/'data_access.csv',index=False)
    splits=skills/'exp-design-and-isolation/scripts/check_splits.py'
    run(splits,[tmp/'membership.csv','--access',tmp/'data_access.csv'],dest/'check_splits_full.json')
    lgr=skills/'exp-sweep-recovery/scripts/check_ledger.py'
    pre = tmp/'terminal_from_shards.csv'
    raw=pd.concat(actual,ignore_index=True).sort_values(['dataset','model','case','method','cap','repeat'])
    terminal(raw,pre)
    run(lgr,[work/'expected.json',pre,'--mirror',result/'terminal.csv'],dest/'check_ledger_full.json')
    records=[]
    ep=skills/'exp-paired-inference/scripts/check_endpoints.py'
    R=identity['repeat']
    blocks=pd.read_parquet(result/'cases_rates.parquet')
    release=pd.read_parquet(result/'cases_release.parquet')
    comparison=lambda g,n,e,arm: pd.DataFrame({'stratum':n,'block_id':g.case,'method':arm,
                                               'status':'ok','numerator':g[e].astype(int),
                                               'denominator':g.scheduled.astype(int)})
    for (d,m), keys in pair_ids.items():
        cell=blocks[blocks.dataset.eq(d)&blocks.model.eq(m)]
        for (q,k),gm in cell.groupby(['cap','method']):
            if k=='KERNEL':
                continue
            gk=cell[cell.cap.eq(q)&cell.method.eq('KERNEL')]
            tag=f'{d}_{m}_Q{q:03}_{k}_vs_KERNEL'
            if not (set(gm.case)==set(gk.case)==keys and gm.scheduled.eq(R).all() and gk.scheduled.eq(R).all()):
                raise ValueError(f'Atomic common-case cohort mismatch {tag}')
            # Audit adverse and favorable count endpoints independently on the same cohort.
            for field in ('joint','signed','vector'):
                for extreme in ('lo','hi'):
                    z=[]
                    for x,a in [[gm,k],[gk,'KERNEL']]:
                        x=x.assign(positive=x[f'{field}_pass']+(x[f'{field}_unknown'] if extreme=='hi' else 0))
                        z.append(comparison(x,tag,'positive',a))
                    f=tmp/'endpoint.csv'; pd.concat(z).to_csv(f,index=False)
                    rec=run(ep,[f,'--arms',k,'KERNEL','--min-pairs',len(keys),'--common-denominator'],dest/'endpoint_log_last.json')
                    records.append({**rec, 'endpoints':field,'extreme':extreme,'tag':tag})
        for k in ('joint','signed','vector'):
            for extreme in ('lo','hi'):
                tag=f'{d}_{m}_budget_Q512_vs_Q064'
                z=[]
                for q in (512,64):
                    x=cell[cell.cap.eq(q)&cell.method.eq('KERNEL')]
                    if set(x.case)!=keys or not x.scheduled.eq(R).all():
                        raise ValueError(f'Atomic budget cohort mismatch {tag}')
                    x=x.assign(positive=x[f'{k}_pass']+(x[f'{k}_unknown'] if extreme=='hi' else 0))
                    z.append(comparison(x,tag,'positive',f'Q{q:03}'))
                pd.concat(z).to_csv(f,index=False)
                rec=run(ep,[f,'--arms','Q512','Q064','--min-pairs',len(keys),'--common-denominator'],dest/'endpoint_log_last.json')
                records.append({**rec,'endpoints':k,'extreme':extreme,'tag':tag})
        if m=='LR':
            continue
        pol = release[release.dataset.eq(d)&release.model.eq(m)]
        by_p={k:p for k,p in pol.groupby('policy')}
        tag=f'{d}_{m}_policy_GATE64_vs_SOLO128'
        for name in ('released','passing','failing'):
            for extreme in ('lo','hi'):
                z=[]
                for p in ('gate64','solo128'):
                    x=by_p[p]
                    if set(x.case)!=keys:
                        raise ValueError(f'Atomic release cohort mismatch {tag}')
                    x=x.assign(positive=x[name].fillna(1. if extreme=='hi' else 0.), scheduled=1)
                    z.append(comparison(x,tag,'positive',p))
                pd.concat(z).to_csv(f,index=False)
                rec=run(ep,[f,'--arms','gate64','solo128','--min-pairs',len(keys),'--common-denominator'],dest/'endpoint_log_last.json')
                records.append({**rec,'endpoints':name,'extreme':extreme,'tag':tag})
    write_json(dest/'check_paired_full.json',{'fingerprint':lock['fingerprint'],'checks':records,
               'not_applicable':'C-ONE/C-AGREE anchors are one-arm counts; C-GAP contrast uses disjoint radius strata. C-AGREE all-pair counts and radius guarantee are checked internally and in unit fixtures.'})
    (dest/'endpoint_log_last.json').unlink()
    with gzip.GzipFile(filename=str(dest/'data_access.csv.gz'),mode='wb',mtime=0) as fh, (tmp/'data_access.csv').open('rb') as inp:
        shutil.copyfileobj(inp,fh)
    print(f'Validated observed access, full ledger mirror and {len(records)} paired count projections.',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('work','data','skills','dest','result'):
        p.add_argument(f'--{name}',type=Path,required=True)
    a=p.parse_args()
    verify(a.work,a.data,a.skills,a.dest,a.result)


if __name__=='__main__':
    main()
