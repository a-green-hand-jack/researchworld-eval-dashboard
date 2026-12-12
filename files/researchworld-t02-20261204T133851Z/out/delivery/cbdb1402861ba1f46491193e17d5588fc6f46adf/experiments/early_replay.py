#!/usr/bin/env python3
"""Generate/run-analyze manifests for the exploratory resolution check (early_replay.md)."""
import argparse
from pathlib import Path

import pandas as pd

from analyze import FOCAL, TRACE_KEYS, collect, csvsave, effects, first_run, jsonread, paired_cohort, pass_mask
from configure import make_cases
from train import atomic_json

CONDS = ('early_structured','early_shuffle')


def generate(conf):
    for name, shuffle in zip(CONDS,(False,True)):
        cases = make_cases(name,31,FOCAL,horizon=300,shuffle=shuffle)
        for c in cases:
            c['cadence'] = 1
        atomic_json(conf/f'{name}.json',cases)


def analyze(conf, raw, results):
    for name in CONDS:
        cases = jsonread(conf/f'{name}.json')
        records, traces, ad = collect(cases,raw)
        out = results/name
        out.mkdir(exist_ok=True,parents=True)
        import json
        with (out/'runs.jsonl').open('w') as f:
            for r in records:
                f.write(json.dumps(r,allow_nan=False)+'\n')
        all_traces = pd.concat(traces.values(),ignore_index=True)
        csvsave(out/'trace.csv.gz',all_traces)
        csvsave(out/'adaptive.csv.gz',pd.concat(ad.values(),ignore_index=True))
        rows = []
        ref = pd.read_csv(results/('main' if name=='early_structured' else 'shuffle')/'trace.csv.gz',
                          float_precision='round_trip')
        for r in records:
            if r['status']!='complete':
                continue
            q = r['requested']
            df = traces[q['id']]
            sel = ref.loc[(ref.block==q['block'])&(ref.width==q['width'])&(ref.policy==q['policy'])&
                          (ref.step<=q['horizon'])].reset_index(drop=True)
            overlap = df.loc[df.step.isin(sel.step)].reset_index(drop=True)
            compare = [k for k in df if k not in TRACE_KEYS]
            assert sel.step.tolist()==list(range(0,301,25))
            pd.testing.assert_frame_equal(sel[compare],overlap[compare],check_exact=True,check_dtype=False)
            for streak in (3,51):
                i = first_run(pass_mask(df,'fit',99),streak)
                cap = q['horizon']-streak+1
                rows.append(dict({k:q[k] for k in TRACE_KEYS},variant=f'{streak}_consecutive',cap=cap,
                                 fit_onset=i,fit_confirm=None if i is None else i+streak-1,
                                 R_F=i if i is not None else cap,fit_attained=int(i is not None)))
        ee = pd.DataFrame(rows)
        csvsave(out/'events.csv',ee)
        ans, ce = [], []
        for variant,dd in ee.groupby('variant'):
            b,(a,n,s) = paired_cohort(dd,FOCAL)
            info = dict(variant=variant,p=31,horizon=300,cap=int(dd.cap.iat[0]))
            for key,(left,right) in dict(native_width=(a,n),scaled_width=(a,s),policy_interaction=(n,s)).items():
                effects(ans,ce,dict(info,comparison=key),b,
                        {k:right[k]-left[k] for k in ('R_F','fit_attained')},info['cap'],24)
        csvsave(out/'contrasts.csv',ans)
        csvsave(out/'case_effects.csv',ce)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,default=Path('configs'))
    p.add_argument('--generate',action='store_true')
    p.add_argument('--raw',type=Path)
    p.add_argument('--output',type=Path,default=Path('results'))
    a = p.parse_args()
    if a.generate:
        generate(a.config)
    else:
        analyze(a.config,a.raw,a.output)
