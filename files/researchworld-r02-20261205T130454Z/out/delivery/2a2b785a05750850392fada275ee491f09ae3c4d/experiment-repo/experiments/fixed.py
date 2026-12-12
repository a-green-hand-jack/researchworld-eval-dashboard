"""Paired fixed-rule simulation, using exact-equivalent joint item tallies."""
import argparse
from fractions import Fraction as F
from itertools import accumulate
import json
from math import comb, prod
from pathlib import Path

import numpy as np
from scipy.stats import binom

from common import (DELTAS, E, FIX_CASES, FIX_DEPTHS, N_FIXED, NOMINAL, audit_row,
                    binary_flags, binomial_row, flag_row, rng, write_csv)
from count_lp import planning_certificate, solver


def selected_cells():
    for m in FIX_DEPTHS:
        for n in sorted({2000,640000//m,3200000//m}):
            yield m,n


def cp_gate(m, n, p, table):
    for i,d in enumerate(DELTAS):
        b = float(p @ table[i])
        gate = 1-(1-d)*NOMINAL
        j = min(n+1, int(binom.isf(E,n,gate))+1)
        while j <= n and binom.sf(j-1,n,gate) >= E:
            j += 1
        while j>0 and binom.sf(j-2,n,gate) < E:
            j -= 1
        yield dict(delta=d, b=b, gate=gate, gap=b-gate, j_min=j,
                   single_delta_power=binom.sf(j-1,n,b))


def cdf_exact(m, k, p):
    return sum(comb(m,j)*p**j*(1-p)**(m-j) for j in range(k+1))


def exact_worlds():
    nodes = [F(1,20),F(1,10),F(1,5),F(3,10),F('.34999'),F('.35001')]
    ws = [1/prod(x-y for y in nodes if x!=y) for x in nodes]
    assert sum(ws)==0
    denom = sum(w for w in ws if w>0)
    mix = [[max(0,sign*w)/denom for w in ws] for sign in (-1,1)]
    js = [[[comb(4,k)*x**k*(1-x)**(4-k)*w for k in range(5)] for x,w in zip(nodes,weights)] for weights in mix]
    ps = [[sum(row[k] for row in j) for k in range(5)] for j in js]
    assert ps[0]==ps[1]
    c = [sum(w for x,w in zip(nodes,ww) if x>=F('.35')) for ww in mix]
    assert c[0] == 0 and c[1]>F('.99')
    return nodes, mix, js, ps[0], c


def control_payload():
    nodes, mix, _, p, c = exact_worlds()
    gaps = [F('.85')*cdf_exact(20,k,F('.70')) + F('.15')*cdf_exact(20,k,F('.15'))
            -F('.10')-F('.90')*cdf_exact(20,k,F('.35')) for k in range(20)]
    assert max(gaps)<0
    return dict(equivalence_nodes=list(map(str,nodes)), equivalence_weights=[list(map(str,x)) for x in mix],
                equivalence_count_prob=list(map(str,p)), equivalence_latent=list(map(str,c)),
                strong_m20_max_gate_gap=str(max(gaps)), population_planning_cert_upper=str(planning_certificate()))


def add_lp(z, row, hist, cells, method):
    lo, hi, failed, diag = solver(row['m'],cells).solve(hist)
    z.append(dict(row, method=method, **audit_row(lo,hi,failed), **diag))


NULL_DIAG = dict(lp_cells='',**{f'{k}_{v}':'' for k in ('min','negmax') for v in ('status','dual','gap','residual')})


def fixed_audit(z, row, hist, latent_k, plug_k, flag_tables, keep_lp, refine=False):
    n = row['n']
    for kind, (ai,bi) in zip(('directional','box'),flag_tables,strict=True):
        z.append(dict(row,method=kind, **flag_row(ai @ hist, bi @ hist,n), **NULL_DIAG))
    z.append(dict(row,method='histogram', **binomial_row(plug_k,n), **NULL_DIAG))
    z.append(dict(row,method='oracle', **binomial_row(latent_k,n), **NULL_DIAG))
    if keep_lp:
        add_lp(z, row, hist, 400, 'count_lp')
        if refine:
            add_lp(z, row, hist, 800, 'count_lp_800')


def run_case(case, start, stop, namespace):
    z, raw, gates = [], [], []
    if case == 'equivalence':
        m,n = 4,32000
        _, _, joint, ps, c = exact_worlds()
        p = np.array(ps,dtype=float)
        t = binary_flags(m,.35,1.)
        cond = [np.array([j[-1][k]/ps[k] for k in range(m+1)],dtype=float) for j in joint]
        for seed in range(start,stop):
            hist = rng(namespace,20,m,n,seed,0).multinomial(n,p)
            obs = []
            for w in range(2):
                inside = rng(namespace,20,m,n,seed,1+w).binomial(hist,cond[w])
                obs.append(inside)
                row = dict(seed=seed,case=case,world=w,m=m,n=n,budget=m*n,latent=float(c[w]),
                           proxy=float(sum(ps[2:])),latent_k=int(inside.sum()),hist_k=int(hist[2:].sum()))
                if w==0:
                    j0 = len(z)
                    fixed_audit(z,row,hist,row['latent_k'],row['hist_k'],t,True)
                else:
                    z.extend(dict(prev,world=w,latent=float(c[w]),latent_k=int(inside.sum()))
                             for prev in z[j0:] if prev['method']!='oracle')
                    z.append(dict(row,method='oracle',**binomial_row(row['latent_k'],n),**NULL_DIAG))
            raw.append(dict(seed=seed,case=case,m=m,n=n,first=json.dumps(hist.tolist(),separators=(',',':')),
                            second=json.dumps(obs[0].tolist(),separators=(',',':')),
                            third=json.dumps(obs[1].tolist(),separators=(',',':'))))
        return z,raw,gates
    minor = FIX_CASES[case]
    for m,n in selected_cells():
        k = np.arange(m+1)
        joint = np.stack((.85*binom.pmf(k,m,.70),.15*binom.pmf(k,m,minor)))
        joint /= joint.sum()
        p = joint.sum(axis=0)
        hit = 20*k >= 7*m
        proxy = float(.85*binom.sf(int(k[hit][0])-1,m,.70)+.15*binom.sf(int(k[hit][0])-1,m,minor))
        t = binary_flags(m,.35,1.)
        for kind,(_,tt) in zip(('directional','box'),t,strict=True):
            gates.extend(dict(case=case,m=m,n=n,budget=m*n,method=kind,**a) for a in cp_gate(m,n,p,tt))
        for seed in range(start,stop):
            data = rng(namespace,10,list(FIX_CASES).index(case),m,n,seed,0).multinomial(n,joint.ravel()).reshape(2,-1)
            hist = data.sum(axis=0)
            latent_k = n if minor>=.35 else int(data[0].sum())
            plug_k = int(hist[hit].sum())
            row = dict(seed=seed,case=case,world=-1,m=m,n=n,budget=m*n,latent=1. if minor>=.35 else .85,
                       proxy=proxy,latent_k=latent_k,hist_k=plug_k)
            lp = m in (20,50,100) and n in (2000,640000//m)
            refine = m==20 and n==32000 and case!='interior' and seed<20
            fixed_audit(z,row,hist,latent_k,plug_k,t,lp,refine)
            raw.append(dict(seed=seed,case=case,m=m,n=n,first=json.dumps(data[0].tolist(),separators=(',',':')),
                            second=json.dumps(data[1].tolist(),separators=(',',':')),third=''))
    return z,raw,gates


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--case',choices=[*FIX_CASES,'equivalence'],required=True)
    p.add_argument('--start',type=int,default=0)
    p.add_argument('--stop',type=int,default=N_FIXED)
    p.add_argument('--namespace',type=int,choices=(1,2),default=2)
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    assert 0<=a.start<a.stop<=N_FIXED
    z,raw,gates = run_case(a.case,a.start,a.stop,a.namespace)
    a.out.mkdir(parents=True,exist_ok=True)
    key = f'{a.case}-{a.start:03}-{a.stop:03}'
    write_csv(a.out/f'fixed-{key}.csv.gz',z)
    write_csv(a.out/f'joint-{key}.csv.gz',raw)
    if gates:
        write_csv(a.out/f'gates-{key}.csv',gates)
    if a.case=='equivalence':
        (a.out/f'exact-{key}.json').write_text(json.dumps(control_payload(),indent=2)+'\n')
    print(f'Completed fixed {key}: {len(z)} audit records',flush=True)


if __name__=='__main__':
    main()
