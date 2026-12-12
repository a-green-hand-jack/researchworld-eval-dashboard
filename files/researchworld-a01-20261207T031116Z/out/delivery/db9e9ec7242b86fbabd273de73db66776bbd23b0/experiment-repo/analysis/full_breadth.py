"""Post-results diagnostic: OLL 20 p.p. mean/median breadth 3 vs 6 on fixed IDs."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from panel import CATEGORIES, digest, pq_write, write_json
from source import SCALE, integer_matrix, load


STATES=('neither','median_only','mean_only','both')


def state(a,b):
    return 'both' if a and b else 'mean_only' if a else 'median_only' if b else 'neither'


def audit(cache, results, out):
    pri=results/'primary'/'ollv2'
    m=json.loads((pri/'manifest.json').read_text())
    assert m['files']=={p.name:digest(p) for p in pri.iterdir() if p.name!='manifest.json'}
    cases={(r['target'],r['rule']):r['k'] for r in pq.read_table(pri/'cases.parquet').to_pylist()
           if r['dose']==20 and r['rule'] in ('mean','median')}
    board=load(cache,'ollv2')
    retain=[i for i in range(len(board.ids)) if not board.flags[i]]
    mat=integer_matrix([board.raw[i] for i in retain],SCALE)
    n,d=mat.shape
    assert d==6 and len(cases)==2*n
    ids=[board.ids[i] for i in retain]
    upper=np.minimum(SCALE,mat+SCALE//5)
    med=lambda y: np.sort(y,axis=-1)[...,2:4].sum(axis=-1)
    # Common normalized numerator for both rules is 2*d*SCALE.
    orig_sum=2*mat.sum(axis=1)
    orig_med=d*med(mat)
    rival_idx=np.arange(n)
    budgets=np.zeros((20,d),dtype=bool)
    for j,s in enumerate(combinations(range(d),3)):
        budgets[j,list(s)]=True
    records=[]; classified=Counter(); moves=Counter()
    for i,t in enumerate(ids):
        q=rival_idx!=i
        rival_sum=int(orig_sum[q].max()); rival_med=int(orig_med[q].max())
        gap_mean=rival_sum-int(orig_sum[i]); gap_median=rival_med-int(orig_med[i])
        if min(gap_mean,gap_median)<0:
            continue  # Strict baseline winner under at least one of the cardinal rules.
        x=mat[i]; u=upper[i]
        triples=np.where(budgets,u,x)
        max3_mean=2*int(triples.sum(axis=1).max()); max3_median=d*int(med(triples).max())
        win3mean=max3_mean>rival_sum; win3median=max3_median>rival_med
        max6_mean=2*int(u.sum()); max6_median=d*int(med(u))
        g_mean=max6_mean-int(orig_sum[i]); g_median=max6_median-int(orig_med[i])
        win6mean=g_mean>gap_mean; win6median=g_median>gap_median
        assert np.all(np.array([win3mean,win3median])<=np.array([win6mean,win6median]))
        for kk, decisions in [(3,(win3mean,win3median)),(6,(win6mean,win6median))]:
            assert decisions==tuple(cases[t,r] is not None and cases[t,r]<=kk for r in ('mean','median'))
        a=state(win3mean,win3median); b=state(win6mean,win6median)
        moves[a,b]+=1
        cross_mean=g_mean>gap_median; cross_median=g_median>gap_mean
        if win6mean==win6median:
            pat=None
        elif cross_mean and cross_median:
            pat='both_crossed_win'
        elif not cross_mean and not cross_median:
            pat='both_crossed_lose'
        elif cross_mean==win6mean:
            pat='gain_preserves'
        else:
            pat='gap_suffices'
        if pat is not None:
            classified[b,pat]+=1
        records.append(dict(target=t,state_k3=a,state_k6=b,mean_gap=gap_mean,median_gap=gap_median,
                            mean_gain_k3=max3_mean-int(orig_sum[i]),median_gain_k3=max3_median-int(orig_med[i]),
                            mean_gain_k6=g_mean,median_gain_k6=g_median,mean_wins_median_gap_k6=cross_mean,
                            median_wins_mean_gap_k6=cross_median,crossed_class_k6=pat))
    n=len(records)
    assert n==4573 and sum(moves.values())==n
    denom=2*d*SCALE
    out.mkdir(parents=True,exist_ok=True)
    summary=dict(scope='post-results extension; not a registered comparison',
                 board='ollv2',endpoint='sole_first',dose=20,dose_unit='percentage_points',
                 n=n, d=d, same_ids_both_breadths=True, diagonal_decisions_checked=4*n, diagonal_disagreements=0,
                 state_order=list(STATES), k3_row_by_k6_column=[[moves[a,b] for b in STATES] for a in STATES],
                 k6_crossed_counts={a:{p:classified[a,p] for p in CATEGORIES} for a in ('median_only','mean_only')},
                 score_gain_and_gap_denominator=denom,median_gain_equals_cap_ids=sum(
                     r['median_gain_k6']==denom//5 for r in records),
                 mean_gain_equals_cap_ids=sum(r['mean_gain_k6']==denom//5 for r in records),
                 primary_manifest_sha256=digest(pri/'manifest.json'))
    pq_write(out/'oll_20pp_crossed_cases.parquet',records)
    write_json(out/'oll_20pp_summary.json',summary)
    write_json(out/'manifest.json',dict(files={p.name:digest(p) for p in sorted(out.iterdir()) if p.name!='manifest.json'}))
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();audit(a.cache,a.results,a.out)
