#!/usr/bin/env python3
"""Independently check paired scope tables from exported capped clocks; no refits."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

BETS = (.125,.25,.50,.75,.95)
WEIGHTS = (.05,.10,.20,.25,.40)
COLUMNS = ('native_L','native_F','native_G','native_order','fork_G')


def difference(x,y):
    return None if x is None or y is None else x-y


def per_block(row,h):
    def clock(arm,k):
        v=row[f'{arm}_{k}cap']
        return int(v) if v else None
    def transformed(arm):
        f,g=clock(arm,'F'),clock(arm,'G')
        lag=difference(g,f)
        return (None if lag is None else max(0,lag),f,g,None if lag is None else max(0,-lag))
    xs=[difference(x,y) for x,y in zip(transformed('W'),transformed('N'),strict=True)]
    valid_policy=row['fork_attach']=='False' or row['fork_valid']=='True'
    xs.append(difference(clock('BF','G'),clock('N','G')) if valid_policy else None)
    return [x/h if x is not None else None for x in xs]


def wealth_log(values,candidate,sign,support):
    m=candidate/support
    logs=[math.log(q)+math.fsum(math.log1p(sign*b*(x/support-m)/(1+sign*m)) for x in values)
          for b,q in zip(BETS,WEIGHTS,strict=True)]
    top=max(logs)
    return top+math.log(math.fsum(math.exp(v-top) for v in logs))


def check_stat(metric,values,radius):
    valid=[x for x in values if x is not None]
    assert metric['n']==len(values) and metric['n_known']==len(valid)
    assert all(-radius<=x<=radius for x in valid)
    if len(valid)==len(values):
        assert math.isclose(metric['mean'],math.fsum(valid)/len(values),abs_tol=1e-12)
    else:
        assert metric['mean'] is None
    tail=metric['one_sided_alpha']; assert tail==.025
    for sign,bound in zip((1,-1),metric['e_ci'],strict=True):
        assert -radius<=bound<=radius
        vals=[x if x is not None else -sign*radius for x in values]
        target=-math.log(tail)
        # Interior roots invert the same published rejection threshold; at the
        # indicated end of the support no rejection occurs before the endpoint.
        if bound == -sign*radius:
            assert wealth_log(vals,bound+sign*radius*1e-10,sign,radius)<=target+1e-6
        else:
            assert math.isclose(wealth_log(vals,bound,sign,radius),target,abs_tol=1e-7)


def check(plan_path,results):
    p=json.loads(plan_path.read_text()); q=json.loads((results/'summary.json').read_text())
    assert p['locked'] and p['phase']==q['phase']=='confirmation'
    assert hashlib.sha256(plan_path.read_bytes()).hexdigest()==q['plan_sha256']
    panels={}
    for name in ('primary','coverage','bridge'):
        cfg=p['defaults']|p['panels'][name]
        n=cfg['prime']; h=cfg['horizon']; roster=cfg.get('block_ids',p['block_ids'])
        with (results/f'{name}_blocks.csv').open(newline='') as f:
            rows=list(csv.DictReader(f))
        ids=[int(r['block']) for r in rows]
        assert len(ids)==len(roster)==len(set(ids)) and set(ids)==set(roster)
        assert all(r['panel']==name and int(r['horizon'])==h and int(r['prime'])==n for r in rows)
        panels[name]={int(r['block']):per_block(r,h) for r in rows}
    a=panels['primary']; verdict=[]
    for name,src,delta in [
        ('coverage',q['coverage_common_support'],q['coverage_minus_primary']),
        ('bridge',q['extra_coverage_comparisons']['bridge-minus-primary'],
         q['extra_coverage_comparisons']['bridge-minus-primary']['differences'])]:
        b=panels[name]; ids=sorted(a.keys()&b.keys())
        assert ids==src['block_ids'] and ids==sorted(b) and src['panel_keys']==['primary',name]
        for i,k in enumerate(COLUMNS):
            lo=[a[j][i] for j in ids];hi=[b[j][i] for j in ids]
            check_stat(src['primary_common'][k],lo,1.)
            check_stat(src['higher_common'][k],hi,1.)
            check_stat(delta[k],[difference(x,y) for x,y in zip(hi,lo,strict=True)],2.)
        verdict.append(dict(panel=name,n_common=len(ids),checked_pointwise_means_and_both_tails=3*len(COLUMNS)))
    return dict(status='PASS',summary_sha256=hashlib.sha256((results/'summary.json').read_bytes()).hexdigest(),scope=verdict)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--results',type=Path,required=True)
    a=p.parse_args(); print(json.dumps(check(a.plan,a.results),indent=2))
