#!/usr/bin/env python3
"""Reconstruct analysis input directories from the normalized result archive.

No training is needed to regenerate aggregate analysis. This does not unpack
optimizer checkpoints; regenerate those by training if reproducing a fork.
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from analyze import TRACE_KEYS


def inflate(results, target, studies):
    for name in studies:
        src = results/name
        records = [json.loads(s) for s in (src/'runs.jsonl').read_text().splitlines()]
        trace = {k:t for k,t in pd.read_csv(src/'trace.csv.gz',float_precision='round_trip').groupby('id')}
        adaptive = {k:t for k,t in pd.read_csv(src/'adaptive.csv.gz',float_precision='round_trip').groupby('id')}
        for r in records:
            case = r['requested']
            dest = target/case['id']
            if r['status']=='missing':
                continue
            dest.mkdir(parents=True,exist_ok=False)
            for label,item in r.items():
                if label!='status' and item is not None:
                    (dest/f'{label}.json').write_text(json.dumps(item,indent=2,allow_nan=False)+'\n')
            if case['id'] in trace:
                t = trace[case['id']]
                if 'resume_from' in case and r['spec']:
                    t = t.loc[t.step>r['spec']['start']]
                t.drop(columns=[*TRACE_KEYS,'fit_acc','held_acc','unseen_acc']).to_csv(dest/'trace.csv',index=False)
            if case['id'] in adaptive:
                a = adaptive[case['id']]
                if 'resume_from' in case and r['spec']:
                    a = a.loc[a.step>r['spec']['start']]
                a.drop(columns=[*TRACE_KEYS]).to_csv(dest/'adaptive.csv',index=False)
            elif r['status']=='complete':
                (dest/'adaptive.csv').write_text('step,w_adaptive_rms,w_adaptive_relative\n')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--target',type=Path,required=True)
    p.add_argument('--studies',nargs='+',required=True)
    a = p.parse_args()
    inflate(a.results,a.target,a.studies)
