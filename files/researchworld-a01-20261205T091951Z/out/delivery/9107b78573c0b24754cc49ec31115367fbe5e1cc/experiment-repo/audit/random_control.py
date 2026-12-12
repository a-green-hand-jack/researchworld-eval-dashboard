"""Uniform size-k task selection at matched caps; exact where tractable."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
import hashlib
from itertools import combinations
from math import ceil, comb, log, sqrt
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np
from scipy.stats import binomtest

from .census import CAPS, MARGIN, RULES, baseline, has, jsonl_writer, read_jsonl
from .frontier import aggregate, capped, rank, replay
from .sources import dump, helm, hf, verify

SEED = 72240
DRAWS = 16384
ALPHA = .05
ERROR_GUARD = 1e-11  # in summed score units for <=57 double operations; exact fallback at/near threshold


def helm_median(x,y,t,k):
    r = rank(len(x),'median')
    b = sum(a<t for a in x)
    need = max(0,b-r+1)
    are = sum(a<t<=e for a,e in zip(x,y))
    num = sum(comb(are,i)*comb(len(x)-are,k-i) for i in range(need,min(k,are)+1) if k-i<=len(x)-are)
    return num,comb(len(x),k)


def sampling_masks(m,k,j):
    rng = Random(SEED+j)
    masks = np.zeros((DRAWS,m),dtype=bool)
    for draw in masks:
        draw[rng.sample(range(m),k)] = True
    assert np.all(masks.sum(axis=1)==k)
    return masks


def helm_mean(x,y,t,mask_f,masks,k):
    d = len(x)*t-sum(x,F(0))
    gain = [b-a for a,b in zip(x,y)]
    g = sorted(gain)
    low,up = sum(g[:k]),sum(g[-k:])
    assert len(x)<=57 and all(0<=a<=1 for a in gain)
    if low >= d or up < d:
        v = int(low>=d)
        return v,1,np.full(len(masks),v,dtype=bool),'exact_extremes',0
    delta = mask_f @ np.asarray(gain,dtype=np.float64) - float(d)
    success = delta>=0
    close = np.flatnonzero(np.abs(delta)<=ERROR_GUARD)
    for i in close:
        success[i]=sum(a for a,z in zip(gain,masks[i]) if z)>=d
    return int(success.sum()),len(success),success,'mc',len(close)


def exact_hf(x,y,t,k):
    cnt = dict.fromkeys(RULES,0)
    for subset in combinations(range(len(x)),k):
        for r in RULES:
            cnt[r] += replay(x,y,subset,r)>=t[r]
    return {r:(cnt[r],comb(len(x),k)) for r in RULES}


def study(panel,primary,out):
    then = perf_counter()
    _,leader,_ = baseline(panel)
    m = len(panel.tasks)
    thresholds = {r:leader[r]+MARGIN for r in RULES}
    cases = read_jsonl(primary/f'{panel.name}-cases.jsonl.gz')
    summary = []
    with jsonl_writer(out/f'{panel.name}-random-cases.jsonl.gz') as add:
        for j,(k,c) in enumerate(((ceil(m/4),F(1,20)),(ceil(m/2),F(1,10)))):
            cohort_draw_counts = {n:np.zeros(DRAWS,dtype=np.int32) for n in ('full','near_top')}
            if panel.name=='helm':
                masks = sampling_masks(m,k,j)
                mask_f = masks.astype(np.float64)
                mask_sha256 = hashlib.sha256(masks.tobytes()).hexdigest()
                # Separate audit check of exact combinatorics on a synthetic small panel.
                x = tuple(F(i,9) for i in (0,1,2,2,4,6,9))
                y = capped(x,c,'absolute')
                for a in range(1,len(x)+1):
                    for t in [F(2,9),F(1,3),F(1,2),F(1)]:
                        assert helm_median(x,y,t,a)==exact_hf(x,y,{'mean':t,'median':t},a)['median']
            bd = []
            for key,case in cases.items():
                x = panel.rows[key]
                y = capped(x,c,'absolute')
                cut = case['cuts'][CAPS.index(c)]['margin']
                if panel.name=='hf':
                    v = exact_hf(x,y,thresholds,k)
                    methods = dict.fromkeys(RULES,'exact_all_size_k_subsets')
                    nn = {r:v[r][0] for r in RULES}
                    dd = {r:v[r][1] for r in RULES}
                    close = 0
                else:
                    a,b,win,method,close = helm_mean(x,y,thresholds['mean'],mask_f,masks,k)
                    u,v = helm_median(x,y,thresholds['median'],k)
                    nn,dd = dict(mean=a,median=u),dict(mean=b,median=v)
                    methods = dict(mean=method,median='exact_hypergeometric')
                    cohort_draw_counts['full'] += win
                    if case['near_top']:
                        cohort_draw_counts['near_top'] += win
                obj = dict(id=key,near_top=case['near_top'],k=k,cap_exact=str(c),cap_pp=float(c*100),rules={})
                for r in RULES:
                    opt = has(k,cut[r]['min_k'])
                    if methods[r]!='mc':
                        assert opt==(nn[r]>0)
                    else:
                        assert opt
                    p = nn[r]/dd[r]
                    ci = (p,p)
                    if methods[r]=='mc':
                        z = binomtest(nn[r],dd[r]).proportion_ci(confidence_level=1-ALPHA,method='exact')
                        ci = (z.low,z.high)
                    obj['rules'][r] = dict(optimized_win=opt,uniform_successes=nn[r],uniform_denominator=dd[r],
                                           uniform_denominator_unit='MC draws' if methods[r]=='mc' else 'equal-weight combinations' if methods[r]!='exact_extremes' else 'analytic deterministic extreme',
                                           probability=p,mc_ci_95=ci if methods[r]=='mc' else None,method=methods[r])
                obj['near_threshold_exact_mc_recomputations']=close
                add(obj)
                bd.append(obj)
            assert len(bd)==len(cases)
            for name in ('full','near_top'):
                rr = [v for v in bd if name=='full' or v['near_top']]
                n = len(rr)
                for r in RULES:
                    sub = [v['rules'][r] for v in rr]
                    mc_n = sum(v['method']=='mc' for v in sub)
                    p = sum((F(v['uniform_successes'],v['uniform_denominator']) for v in sub),F(0))/n
                    optimized = F(sum(v['optimized_win'] for v in sub),n)
                    assert p <= optimized
                    mci = se = None
                    if mc_n:
                        draws = cohort_draw_counts[name]/n
                        assert abs(float(draws.mean())-float(p))<1e-15
                        se = float(draws.std(ddof=1)/sqrt(DRAWS))
                        half = mc_n/n*sqrt(log(2/ALPHA)/(2*DRAWS))
                        always = sum(v['method']!='mc' and v['probability']==1 for v in sub)/n
                        mci = [max(always,float(p)-half),min(always+mc_n/n,float(p)+half)]
                    summary.append(dict(cohort=name,n=n,k=k,cap_pp=float(c*100),rule=r,optimized_n=int(optimized*n),
                                        uniform_rate=float(p),uniform_rate_exact=str(p),optimized_minus_uniform_rate=float(optimized-p),
                                        estimator_methods=dict(Counter(v['method'] for v in sub)),mc_draws=DRAWS if mc_n else 0,
                                        mc_seed=SEED+j if mc_n else None,mc_mask_sha256=mask_sha256 if mc_n else None,
                                        mc_census_mean_se=se,mc_census_mean_hoeffding_ci_95=mci))
    dump(out/f'{panel.name}-random.json',dict(panel=panel.name,endpoint='margin',margin_pp=float(MARGIN*100),results=summary))
    print(f'{panel.name}: two matched random control cuts for {len(cases)} paired cases in {perf_counter()-then:.2f}s',flush=True)


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--primary',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    verify(a.cache)
    for p in (helm(a.cache),hf(a.cache)):
        study(p,a.primary,a.out)
