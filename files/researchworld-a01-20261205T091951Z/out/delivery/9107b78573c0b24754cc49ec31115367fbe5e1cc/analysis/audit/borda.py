"""Strict many-rival Borda control (doubled midranks; exact certificates)."""
from argparse import ArgumentParser
from bisect import bisect_left, bisect_right
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .census import CAPS, RULES, baseline, competition, has, jsonl_writer, read_jsonl, widths
from .frontier import capped
from .sources import dump, helm, hf, verify


def midrank_points(values):
    """Two points per lower row; one per tied rival; zero above."""
    s = sorted(values)
    return [bisect_left(s,v)+bisect_right(s,v)-1 for v in values]


def scores(rows):
    columns = tuple(zip(*rows))
    per_col = np.asarray([midrank_points(col) for col in columns], dtype=np.int64)
    return columns, per_col, np.sum(per_col, axis=0)


def effects(columns, base_task, target, y):
    n = len(columns[0])
    m = len(columns)
    gt = np.empty(m, dtype=np.int64)
    loss = np.empty((n,m), dtype=np.int64)
    for j, (v,new) in enumerate(zip(columns,y)):
        prior = v[target]
        assert prior<=new
        if prior==new:
            gt[j] = 0
            loss[:,j] = 0
            continue
        sorted_col = sorted(v)
        ng = bisect_left(sorted_col,new)+bisect_right(sorted_col,new)-2  # exclude old target, now strictly below new
        gt[j] = ng-base_task[j,target]
        loss[:,j] = [(2 if a>prior else int(a==prior))-(2 if a>new else int(a==new)) for a in v]
        loss[target,j] = 0
    assert (gt>=0).all() and (loss>=0).all()
    return gt+loss


def direct_replay(columns,target,y,subset):
    """Rerank everyone independently, with explicit contiguous tie blocks."""
    n=len(columns[0])
    values = [0]*n
    z=set(subset)
    for j,v in enumerate(columns):
        t = list(v)
        if j in z:
            t[target] = y[j]
        s = sorted(range(n),key=t.__getitem__)
        lo = 0
        while lo<n:
            hi = lo+1
            while hi<n and t[s[lo]]==t[s[hi]]:
                hi += 1
            for i in s[lo:hi]:
                values[i] += lo+hi-1
            lo=hi
    return np.asarray(values,dtype=np.int64)


def brute_cover(g,b):
    m=g.shape[1]
    best=None
    for mask in range(1<<m):
        chosen=tuple(j for j in range(m) if mask>>j&1)
        if best is not None and len(chosen)>=len(best):
            continue
        if np.all(g[:,chosen].sum(axis=1)>=b):
            best=chosen
    return best


def certify_at_width(g,b,k,max_nodes=2_000_000):
    """Complete integer depth-first verification, unless explicit node limit.

    At each node, allow each rival its own optimal remaining task subset as
    an optimistic bound. Pruning when any rival cannot be cleared is exact.
    Returns (witness or None, nodes, status).
    """
    n,m = g.shape
    if k<0:
        return None,0,'infeasible'
    order = sorted(range(m), key=lambda j:-int(g[:,j].sum()))
    g=g[:,order]
    upper = [np.pad(np.cumsum(-np.sort(-g[:,i:],axis=1),axis=1),((0,0),(1,0))) for i in range(m+1)]
    nodes=0

    def go(i,ell,remaining,curr):
        nonlocal nodes
        nodes+=1
        if nodes>max_nodes:
            raise TimeoutError('integer certification node budget')
        if (remaining<=0).all():
            return curr
        ell = min(ell,m-i)
        if not ell or (remaining>upper[i][:,ell]).any():
            return None
        if ell==m-i:
            return curr+tuple(order[i:])
        s = go(i+1,ell-1,remaining-g[:,i],curr+(order[i],))
        if s is not None:
            return s
        return go(i+1,ell,remaining,curr)

    try:
        chosen=go(0,k,b,())
        return chosen,nodes,'infeasible' if chosen is None else 'feasible'
    except TimeoutError:
        return None,nodes,'node_limit'


def solve(g,b):
    n,m=g.shape
    if np.any(g.sum(axis=1)<b):
        return dict(min_k=None,witness=None,status='proved_empty_all_cap',lower_k=None,upper_k=None,
                    milp_status=None,certify_nodes=0)
    if m<=8:
        s=brute_cover(g,b)
        assert s is not None
        return dict(min_k=len(s),witness=s,status='exact_exhaustive',lower_k=len(s),upper_k=len(s),
                    milp_status=None,certify_nodes=0)
    opt = milp(np.ones(m),integrality=np.ones(m),bounds=Bounds(0,1),
               constraints=LinearConstraint(g,lb=b,ub=np.inf),
               options={'time_limit':30,'mip_rel_gap':0})
    candidate = () if opt.x is None else tuple(np.flatnonzero(opt.x>=0.5).tolist())
    if (g[:,candidate].sum(axis=1)<b).any():
        candidate=tuple(range(m))
    # Independent exact lower bound, not the rounded MILP objective.
    sums = np.cumsum(-np.sort(-g,axis=1),axis=1)
    lower = int(np.argmax(sums>=b[:,None],axis=1).max())+1 if n else 0
    nodes = 0
    while lower < len(candidate):
        s,nn,status=certify_at_width(g,b,len(candidate)-1)
        nodes += nn
        if status=='infeasible':
            lower=len(candidate)
        elif status=='feasible':
            assert len(s)<len(candidate) and (g[:,s].sum(axis=1)>=b).all()
            candidate=s
        else:
            break
    known=lower==len(candidate)
    return dict(min_k=len(candidate) if known else None,witness=candidate,
                status='exact_integer_verified' if known else 'unknown_between_bounds',lower_k=lower,upper_k=len(candidate),
                milp_status=int(opt.status),milp_nodes=int(opt.mip_node_count) if opt.mip_node_count is not None else None,certify_nodes=nodes)


def trials():
    random=Random(835145)
    for ii in range(45):
        n=random.randrange(2,8)
        m=random.randrange(2,7)
        rows=tuple(tuple(F(random.randrange(11),10) for _ in range(m)) for _ in range(n))
        columns,bt,base=scores(rows)
        t=random.randrange(n)
        y=capped(rows[t],F(random.randrange(11),10),'absolute')
        gt=effects(columns,bt,t,y)
        need=1+base-base[t]
        relevant=[r for r in range(n) if r!=t and need[r]>0]
        g,b=gt[relevant],need[relevant]
        good=[]
        for mask in range(1<<m):
            s=tuple(j for j in range(m) if mask>>j&1)
            v=direct_replay(columns,t,y,s)
            vs=np.arange(n)!=t
            assert np.array_equal((v[t]-v)[vs], (base[t]-base+gt[:,s].sum(axis=1))[vs])
            if v[t] > max(v[vs]):
                good.append(len(s))
        opt=solve(g,b)
        expected=min(good,default=None)
        assert opt['min_k']==expected
        for k in range(m+1):
            _,_,status=certify_at_width(g,b,k)
            assert status==('feasible' if expected is not None and expected<=k else 'infeasible')
    print('Borda: 45 seeded tiny score fields; every subset reranked and integer bounds verified',flush=True)


def study(panel,primary,out):
    then=perf_counter()
    name=panel.name
    keys=list(panel.rows)
    col,bt,base=scores(tuple(panel.rows.values()))
    agg,_,_=baseline(panel)
    rank={r:competition(v) for r,v in agg.items()}
    rank['borda']=competition(dict(zip(keys,map(int,base))))
    top20 = {k for k in keys if any(rank[r][k]<=20 for r in rank)}
    common = {k for k in top20 if all(rank[r][k]>1 for r in rank)}
    primary_cases=read_jsonl(primary/f'{name}-cases.jsonl.gz')
    assert common<=primary_cases.keys()
    cases=[]
    for j,key in enumerate(keys):
        if key not in common:
            continue
        relevant=np.where((np.arange(len(keys))!=j)&(base>=base[j]))[0]
        b=(base-base[j]+1)[relevant]
        for ic,c in enumerate(CAPS):
            y=capped(panel.rows[key],c,'absolute')
            g=effects(col,bt,j,y)
            row=solve(g[relevant],b)
            subset=row['witness']
            if subset is None:
                subset=tuple(range(len(y)))
            final=direct_replay(col,j,y,subset)
            others=np.arange(len(keys))!=j
            assert np.array_equal((final[j]-final)[others],(base[j]-base+g[:,subset].sum(axis=1))[others])
            nearest=int(max(final[others]))
            diff=int(final[j])-nearest
            assert (row['status']=='proved_empty_all_cap') == (diff<=0)
            row.update(id=key, cap_pp=float(c*100),cap_exact=str(c),baseline_rank={r:rank[r][key] for r in rank},
                       borda_min_gap_doubled_points_at_witness=diff,binding_rival_n=len(relevant),
                       replay_closest_rivals=[k for i,k in enumerate(keys) if i!=j and final[i]==nearest],
                       strict_cardinal_min_width={r:primary_cases[key]['cuts'][ic]['sole'][r]['min_k'] for r in RULES})
            cases.append(row)
    m=len(panel.tasks)
    counts=[]
    for c in CAPS:
        for k in widths(m):
            cc=Counter()
            for r in cases:
                if r['cap_exact']!=str(c):
                    continue
                b='W' if has(k,r['upper_k']) else ('U' if r['status'].startswith('unknown') and k>=r['lower_k'] else 'L')
                a=['W' if has(k,r['strict_cardinal_min_width'][name]) else 'L' for name in RULES]
                cc[''.join(a+[b])]+=1
            assert sum(cc.values())==len(common)
            counts.append(dict(cap_pp=float(c*100),k=k,n=len(common),
                               order='mean,median,borda; W sole win, L no sole win, U unknown',counts=dict(cc)))
    dump(out/f'{name}-borda.json',dict(panel=name,field_n=len(keys),m=m,top20_union_n=len(top20),paired_n=len(common),
                                       baseline_tied_or_first_excluded_n=len(top20-common),
                                       leader_ids={r:[k for k in keys if rr[k]==1] for r,rr in rank.items()},
                                       case_cut_status_counts=dict(Counter(r['status'] for r in cases)),grid=counts))
    with jsonl_writer(out/f'{name}-borda-cases.jsonl.gz') as add:
        assert len({(r['id'],r['cap_exact']) for r in cases})==len(cases)==len(common)*len(CAPS)
        for r in cases:
            add(r)
    print(f'{name}: {len(common)} restricted Borda targets at {len(CAPS)} caps, {perf_counter()-then:.2f} s',flush=True)


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--primary',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    trials()
    verify(a.cache)
    for p in (helm(a.cache),hf(a.cache)):
        study(p,a.primary,a.out)
