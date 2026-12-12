#!/usr/bin/env python3
"""Descriptive stability/width-ladder diagnostics, not primary outcome definitions."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from analyze import csvsave, effects, paired_cohort


def longest(mask):
    d = np.diff(np.r_[False,mask,False].astype(np.int8))
    width = np.flatnonzero(d==-1)-np.flatnonzero(d==1)
    return int(width.max()) if len(width) else 0


def assess(tr,events):
    out = []
    keys = ['id','p','block','width','policy','horizon','state','held_onset','held_confirm']
    for _,r in events.iterrows():
        trace = tr[r.id].sort_values('step')
        post = trace.loc[trace.step>r.held_confirm] if pd.notna(r.held_confirm) else trace.iloc[:0]
        end = trace.loc[trace.step>=r.horizon-1000]
        good = lambda d: 100*d.held_correct >= 95*d.held_n
        fit = lambda d: 100*d.fit_correct >= 99*d.fit_n
        out.append(dict(r[keys].to_dict(),terminal_checkpoints=len(end),
                        held_final_accuracy=float(trace.held_acc.iat[-1]),
                        fit_final_accuracy=float(trace.fit_acc.iat[-1]),
                        held_95_all_last_1000=int(good(end).all()),
                        fit_99_all_last_1000=int(fit(end).all()),
                        held_95_fraction_last_1000=float(good(end).mean()),
                        fit_99_fraction_last_1000=float(fit(end).mean()),
                        held_longest_95_eval_streak=longest(good(trace)),
                        held_postconfirm_checkpoints=len(post),
                        held_95_fraction_postconfirm=float(good(post).mean()) if len(post) else None))
    return pd.DataFrame(out)


def analyze(directory):
    e = pd.read_csv(directory/'events.csv').query("variant == 'base'")
    tr = dict(tuple(pd.read_csv(directory/'trace.csv.gz').groupby('id')))
    d = assess(tr,e)
    csvsave(directory/'stability_cases.csv',d)
    group = d.groupby(['p','width','policy','horizon'])
    summary = group.agg(n=('id','size'),held_final_median=('held_final_accuracy','median'),
                        fit_final_median=('fit_final_accuracy','median'),
                        held_terminal_all_n=('held_95_all_last_1000','sum'),
                        fit_terminal_all_n=('fit_99_all_last_1000','sum'),
                        held_terminal_median_fraction_good=('held_95_fraction_last_1000','median'),
                        fit_terminal_median_fraction_good=('fit_99_fraction_last_1000','median'),
                        held_postconfirm_median_fraction_good=('held_95_fraction_postconfirm','median'),
                        held_postconfirm_fraction_good_n=('held_95_fraction_postconfirm','count')).reset_index()
    csvsave(directory/'stability_summary.csv',summary)
    ans,ce = [],[]
    interval = {'R_F':'R_F','R_G':'R_G','D':'D','L_H':'L_H',
                'fit_attained':'fit_attained','held_attained':'held_attained','delayed':'delayed'}
    if {32,64,128,256}.issubset(e.width.unique()):
        steps = (32,64,128,256)
        common = dict(variant='base_descriptive_adjacent',p=int(e.p.iat[0]),horizon=int(e.horizon.iat[0]),cap=int(e.cap.iat[0]))
        for pol in ('native','scaled'):
            for a,b in zip(steps,steps[1:]):
                matcher = lambda w: 'native' if w==64 else pol
                blocks,(left,right) = paired_cohort(e,[(a,matcher(a)),(b,matcher(b))])
                comp = dict(common,comparison=f'{pol}_{b}_minus_{a}',left_width=a,right_width=b,policy=pol)
                effects(ans,ce,comp,blocks,{x:right[k]-left[k] for x,k in interval.items()},common['cap'],24)
        csvsave(directory/'ladder_contrasts.csv',ans)
        csvsave(directory/'ladder_case_effects.csv',ce)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--studies',nargs='+',required=True)
    a = p.parse_args()
    for study in a.studies:
        analyze(a.results/study)
