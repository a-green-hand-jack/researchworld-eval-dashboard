"""Validate exact control ledgers and recompute paired draw-level summaries."""
import argparse
from fractions import Fraction
from itertools import product
import json
from math import comb, isclose, log, sqrt
from pathlib import Path
from statistics import mean, stdev

import pyarrow.parquet as pq

from panel import PLAN, RULES, digest
from verify import csvless_keys


def verify(root,b):
    path=root/'control'/b
    pri=root/'primary'/b
    m=json.loads((path/'manifest.json').read_text())
    assert m['primary_manifest_sha256']==digest(pri/'manifest.json')
    assert m['files']=={f.name:digest(f) for f in path.iterdir() if f.name!='manifest.json'}
    p=PLAN['uniform_control']
    s=json.loads((path/'summary.json').read_text())
    n,d=s['n'],s['d']; ks=sorted({1,(d+3)//4}); cs=p['caps_pp']; cohorts=['all_eligible','joint_three_rule','cardinal_pair']
    assert (n,d)==(PLAN['primary'][b]['eligible_rows'],PLAN['primary'][b]['tasks'])
    assert s['seed']==p['seed']
    targets={r['target']:r for r in pq.read_table(pri/'targets.parquet').to_pylist()}
    cases=csvless_keys(pq.read_table(path/'cases.parquet').to_pylist(),('target','dose','breadth','rule'),
                      product(targets,cs,ks,RULES))
    primal={(r['target'],r['dose'],r['rule']):r['k'] for r in pq.read_table(pri/'cases.parquet').to_pylist()}
    rows=csvless_keys(s['rows'],('scope','dose','breadth'),product(cohorts,cs,ks))
    draws=pq.read_table(path/'draws.parquet').to_pylist()
    expected_keys=[(c,k,j) for c,k in product(cs,ks)
                   for j in range(comb(d,k) if d<=6 or k==1 else p['draws_when_not_exact'])]
    draw=csvless_keys(draws,('dose','breadth','draw'),expected_keys)
    assert len(cases)==m['case_rows'] and len(draw)==m['draw_rows']
    close=lambda x,y:isclose(x,y,rel_tol=1e-10,abs_tol=2e-14)
    for k in ks:
        exact = d<=6 or k==1
        B = comb(d,k) if exact else p['draws_when_not_exact']
        masks=[draw[cs[0],k,j]['support_mask'] for j in range(B)]
        assert all(0 < z < 1<<d and z.bit_count()==k for z in masks)
        assert not exact or len(set(masks))==B
        for c in cs:
            assert [draw[c,k,j]['support_mask'] for j in range(B)]==masks
            for t,r in product(targets,RULES):
                record=cases[t,c,k,r]; threshold=primal[t,c,r]
                assert record['oracle_can_win']==(threshold is not None and threshold<=k)
                assert record['evaluated_supports']==B
                hits=record['winning_supports_or_draws']; assert 0<=hits<=B
                assert hits==0 or record['oracle_can_win']
                a,b2=record['uniform_exact_num'],record['uniform_exact_den']
                if exact:
                    assert a==hits and b2==B
                elif r=='median':
                    assert b2==comb(d,k) and a is not None and 0<=a<=b2
                elif a is not None:
                    assert a in (0,1) and b2==1 and hits==B*a
            for scope in cohorts:
                t0=[t for t in targets if scope=='all_eligible' or targets[t][scope]]
                rr=rows[scope,c,k]; assert rr['draws']==B and rr['eligible']==len(t0)
                as_draw={}; es={}; unknown={}
                scale=sqrt(log(40)/(2*B)); N=len(t0)
                for rule in RULES:
                    z=rr['rule_rates'][rule]
                    cr=[cases[t,c,k,rule] for t in t0]
                    no=sum(a['oracle_can_win'] for a in cr)
                    ds=[draw[c,k,j][f'{scope}_{rule}_wins'] for j in range(B)]
                    as_draw[rule]=[v/N for v in ds]
                    assert all(0<=v<=no for v in ds) and sum(ds)==sum(a['winning_supports_or_draws'] for a in cr)
                    assert z['oracle_n']==no and close(z['oracle_rate'],no/N)
                    mu=mean(as_draw[rule]); assert close(z['uniform_mc_or_exact_mean'],mu)
                    mcse=0. if exact else stdev(as_draw[rule])/sqrt(B)
                    assert close(z['uniform_mc_se'],mcse)
                    if exact or rule=='median':
                        e=float(sum(Fraction(q['uniform_exact_num'],q['uniform_exact_den']) for q in cr)/N)
                    else:
                        e=mu
                    es[rule]=e
                    assert close(z['uniform_estimate'],e) and close(z['oracle_minus_uniform'],no/N-e), (scope,c,k,rule,z,e,no/N-e)
                    assert close(z['oracle_minus_uniform_mc_se'],0. if exact or rule=='median' else mcse)
                    unknown[rule] = 0 if exact else sum(q['uniform_exact_num'] is None or
                                          0<q['uniform_exact_num']<q['uniform_exact_den'] for q in cr)
                    assert z['nondegenerate_targets_for_support_draw']==unknown[rule]
                    assert close(z['oracle_minus_uniform_95_hoeffding_halfwidth'],0. if rule=='median' else unknown[rule]/N*scale)
                for a,b2 in [('median','mean'),('borda','mean'),('borda','median')]:
                    z=rr['paired_uniform_differences'][f'{a}_minus_{b2}']
                    dif=[v-w for v,w in zip(as_draw[a],as_draw[b2])]
                    eps=0. if exact else stdev(dif)/sqrt(B)
                    assert close(z['paired_mc_or_exact_mean'],mean(dif)) and close(z['conditional_mc_se'],eps)
                    assert close(z['paired_mc_95_hoeffding_halfwidth'],(unknown[a]+unknown[b2])/N*scale)
                    assert close(z['uniform_summary_difference'],es[a]-es[b2])
                    a_values=as_draw[a] if a!='median' else [es[a]]*B
                    b_values=as_draw[b2] if b2!='median' else [es[b2]]*B
                    assert close(z['uniform_summary_difference_mc_se'],0. if exact else
                                 stdev(v-w for v,w in zip(a_values,b_values))/sqrt(B))
    print(dict(board=b,control_cases=len(cases),control_draw_rows=len(draw),paired_summary_rows=len(rows)),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--board',required=True,choices=list(PLAN['primary']));a=p.parse_args();verify(a.out,a.board)
