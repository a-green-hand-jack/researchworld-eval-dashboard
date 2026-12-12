#!/usr/bin/env python3
"""Finite-bank search replay and iid latent-Gaussian calibration experiment."""
import argparse
import csv
import json
from functools import lru_cache
from pathlib import Path
import resource
import time

import numpy as np
from scipy.special import ndtri
from scipy.stats import binom, hypergeom

K_ALL = 24
K_GRID = (4, 12, K_ALL)
N_GRID = (28, 56, 112, 224)
PRIMARY_N = 112
R_REAL = 6000
R_SIM = 6000
REAL_SEED = 981149
SIM_SEED = 871024
ALPHA = .05


def meanse(x):
    a = np.asarray(x, dtype=float)
    return [float(a.mean()), float(a.std(ddof=1)/np.sqrt(a.size))] if a.size >= 2 else [None, None]


def wilson(k, n, alpha=ALPHA):
    z = ndtri(1-alpha/2)
    x = np.asarray(k)/n
    d = 1+z*z/n
    c = (x+z*z/(2*n))/d
    r = z*np.sqrt(x*(1-x)/n+z*z/(4*n*n))/d
    return np.clip(c-r, 0, 1), np.clip(c+r, 0, 1)


def prop(x):
    a = np.asarray(x, dtype=bool)
    k, n = int(a.sum()), a.size
    ci = list(map(float, wilson(k, n))) if n else [None, None]
    return {'k': k, 'n': n, 'p': k/n if n else None, 'ci': ci}


def interval_lookup(m, n, alpha=ALPHA):
    """Central equal-tail inversion; integer success-total endpoints."""
    ks = np.arange(n+1)[None, :]
    ms = np.arange(m+1)[:, None]
    good = (hypergeom.cdf(ks, m, ms, n) >= alpha/2) & (hypergeom.sf(ks-1, m, ms, n) >= alpha/2)
    assert good.any(axis=0).all()
    lower = good.argmax(axis=0)
    upper = m-good[::-1].argmax(axis=0)
    assert np.array_equal(good, (ms>=lower) & (ms<=upper))
    return lower, upper


def binomial_lookup(n, alpha=ALPHA):
    from scipy.stats import beta
    k = np.arange(n+1)
    lo, hi = np.zeros(n+1), np.ones(n+1)
    lo[1:] = beta.ppf(alpha/2, k[1:], n-k[1:]+1)
    hi[:-1] = beta.ppf(1-alpha/2, k[:-1]+1, n-k[:-1])
    return lo, hi


def radius(n, k, scale=1):
    return scale*np.sqrt(np.log(2*k/ALPHA)/(2*n))


def interval_metrics(x, y, lo, hi):
    err = x-y
    return {'bias': meanse(err), 'rmse': float(np.sqrt(np.mean(err**2))),
            'coverage': prop((lo-1e-12 <= y) & (y <= hi+1e-12)), 'width': meanse(hi-lo)}


def shifted_interval(x, rad):
    return np.maximum(0, x-rad), np.minimum(1, x+rad)


def read_bank(pred, manifest, expected):
    with Path(manifest).open(newline='') as f:
        metadata = list(csv.DictReader(f))[:expected]
    with Path(pred).open(newline='') as f:
        records = list(csv.DictReader(f))
    assert len(metadata)==len(records)==expected and expected%14==0
    assert [int(r['id']) for r in records]==[int(r['id']) for r in metadata]
    assert len(set(r['id'] for r in records))==expected
    subjects = [r['subject'] for r in metadata[:14]]
    assert len(set(subjects)) == 14 and [r['subject'] for r in metadata] == subjects*(expected//14)
    bank = []
    for r,m in zip(records,metadata):
        labels = 'ABCDEFGHIJ'[:int(m['noptions'])]
        guesses = [r[f'p{i}'] for i in range(K_ALL)]
        assert all(g in labels and len(g)==1 for g in guesses)
        assert m['gold'] in labels
        bank.append([g==m['gold'] for g in guesses])
    tokens = {f:sum(int(r[f]) for r in records) for f in ('logical_tokens','prefix_tokens','suffix_tokens')}
    chance = float(np.mean([1/int(m['noptions']) for m in metadata]))
    return np.asarray(bank, dtype=np.int8), tokens, subjects, chance


def draw_design(rng, reps, bank_n):
    # Shape: replicate, within-subject rank, subject. Columns are permuted independently.
    assert bank_n % 14 == 0
    ranks = rng.random((reps, bank_n//14, 14)).argsort(axis=1)
    search = (ranks*14 + np.arange(14)).reshape(reps, bank_n)
    audit = rng.random((reps, bank_n))
    # Each nested panel includes anchor 0. Sorting implements lowest-ID tie break.
    panels = np.column_stack((np.zeros(reps, dtype=int), 1+rng.random((reps,K_ALL-1)).argsort(axis=1)))
    return search, audit, panels


def audit_indices(audit_key, s, h):
    key = audit_key.copy()
    np.put_along_axis(key,s,np.inf,axis=1)
    return key.argpartition(h-1, axis=1)[:, :h]


def choose(count, panel):
    c = np.take_along_axis(count, panel, axis=1)
    r = np.arange(len(count))
    # max count first, then min global candidate ID, even when panel order is random.
    index = (K_ALL*c-panel).argmax(axis=1)
    return panel[r,index]


def cell(bank, s_count, j, n, oracle):
    r = np.arange(len(j))
    N = len(bank)
    tot = bank.sum(axis=0)
    w = s_count[r,j]
    train = w/n
    unseen = (tot[j]-w)/(N-n)
    unseen_adv_count = tot[j]-w-(tot[0]-s_count[:,0])
    lead = w > s_count[:,0]
    result = {
        'gap': meanse(train-unseen), 'train': meanse(train), 'unseen': meanse(unseen),
        'library_regret': meanse((oracle-tot[j])/N),
        'empirical_excess': meanse(train-oracle/N), 'bank_adv': meanse((tot[j]-tot[0])/N),
        'train_adv': meanse((w-s_count[:,0])/n),
        'unseen_adv': meanse(unseen_adv_count/(N-n)),
        'leads': prop(lead), 'negative': prop(unseen_adv_count[lead]<0),
        'ties': prop(unseen_adv_count[lead]==0), 'nonpositive': prop(unseen_adv_count[lead]<=0),
    }
    return result, w, unseen, unseen_adv_count


@lru_cache(maxsize=None)
def conditional_sign_lookup(m, h):
    """Worst-case conditional p-values under T_plus <= T_minus.

    Result indexed by observed (discordant, winner_only). For fixed a discordant
    draws, feasible population discordance is in [a, m-h+a]. Conditional on a,
    the winner-only count is hypergeometric; its largest tail at each feasible
    total d uses floor(d/2) winner-only items.
    """
    table = np.ones((h+1,h+1))
    for a in range(1,h+1):
        d = np.arange(a,m-h+a+1)[:,None]
        k = np.arange(a+1)[None,:]
        table[a,:a+1] = hypergeom.sf(k-1,d,d//2,a).max(axis=0)
    return table


def paired_audit(bank, audit, j, bounds):
    difference = bank[audit,j[:,None]]-bank[audit,0]
    plus = (difference == 1).sum(axis=1)
    minus = (difference == -1).sum(axis=1)
    lo, hi = bounds
    certified = lo[plus] > hi[minus]
    return certified, plus, minus


def intervals(bank, search, audit_key, s_count, j, n, h, w, unseen, unseen_adv_count):
    N = len(bank)
    m = N-n
    audit = audit_indices(audit_key,search[:,:n],h)
    # Assert disjointness sample-wise, not just pooled.
    testkey = audit_key.copy()
    np.put_along_axis(testkey, search[:,:n], np.inf, axis=1)
    assert np.isfinite(np.take_along_axis(testkey,audit,axis=1)).all()
    v = bank[audit,j[:,None]].sum(axis=1)
    b = interval_lookup(m,h)
    lo, hi = b
    certified, plus, minus = paired_audit(bank,audit,j,b)
    audited_adv = (plus-minus)/h
    conditional = conditional_sign_lookup(m,h)[plus+minus,plus] <= ALPHA
    naive_lead = w > s_count[:,0]
    out = {'naive': interval_metrics(w/n,unseen,*wilson(w,n)),
           'uniform': interval_metrics(w/n,unseen,*shifted_interval(w/n,radius(n,K_ALL,N/m))),
           'audit': interval_metrics(v/h,unseen,lo[v]/m,hi[v]/m),
           'decision': {'naive_positive': prop(naive_lead),
                        'naive_false_positive': prop(naive_lead & (unseen_adv_count<=0)),
                        'naive_true_positive': prop(naive_lead[unseen_adv_count>0]),
                        'audit_positive': prop(certified),
                        'audit_false_positive': prop(certified & (unseen_adv_count<=0)),
                        'audit_true_positive': prop(certified[unseen_adv_count>0]),
                        'conditional_positive': prop(conditional),
                        'conditional_false_positive': prop(conditional & (unseen_adv_count<=0)),
                        'conditional_true_positive': prop(conditional[unseen_adv_count>0]),
                        'audit_adv_bias': meanse(audited_adv-unseen_adv_count/m),
                        'target_positive': prop(unseen_adv_count>0)}}
    return out


def correlations(bank):
    # Center by subject; column permutations preserve these subject-level means.
    x = bank.reshape(-1,14,K_ALL).astype(float)
    xc = (x-x.mean(axis=0)).reshape(-1,K_ALL)
    cor = np.corrcoef(xc,rowvar=False)[np.triu_indices(K_ALL,1)]
    return float(np.nanmean(cor))


def real_results(bank, tokens, subjects, chance, reps=R_REAL):
    N = len(bank)
    assert N > 2*max(N_GRID)
    rng = np.random.default_rng(REAL_SEED)
    search,audit_key,panels = draw_design(rng,reps,N)
    count = {n:bank[search[:,:n]].sum(axis=1) for n in N_GRID}
    tot = bank.sum(axis=0)
    grid, caches = {}, {}
    for n in N_GRID:
        for k in K_GRID:
            p = panels[:,:k]
            j = choose(count[n],p)
            oracle = tot[p].max(axis=1)
            ans,w,unseen,adv = cell(bank,count[n],j,n,oracle)
            grid[f'{n}/{k}'] = ans
            if k == K_ALL:
                caches[n] = (j,w,unseen,adv)
    main, half = PRIMARY_N, PRIMARY_N//2
    main_metrics = intervals(bank,search,audit_key,count[main],caches[main][0],main,main,*caches[main][1:])
    half_metrics = intervals(bank,search,audit_key,count[half],caches[half][0],half,half,*caches[half][1:])
    # Policy-quality comparison on the *same* untouched complement of the larger search.
    r = np.arange(reps)
    all_seen = count[main]
    full_score = caches[main][2]
    half_j = caches[half][0]
    half_score = (tot[half_j]-all_seen[r,half_j])/(N-main)
    fixed = {'full_accuracy': meanse(full_score), 'half_accuracy': meanse(half_score),
             'paired_half_minus_full': meanse(half_score-full_score), 'metrics_half': half_metrics['audit']}
    # Race: 24 on 28, top 12 through 56, top 6 through 112. Counts cumulative.
    candidates = np.argsort(-count[28], axis=1, kind='stable')[:,:12]
    c56 = np.take_along_axis(K_ALL*count[56]-np.arange(K_ALL),candidates,axis=1)
    candidates = np.take_along_axis(candidates,np.argsort(-c56,axis=1)[:,:6],axis=1)
    j = choose(count[112],candidates)
    race, wr, tr, ar = cell(bank,count[112],j,112,np.full(reps,tot.max()))
    race['metrics'] = intervals(bank,search,audit_key,count[112],j,112,112,wr,tr,ar)['audit']
    race['calls'] = 24*28+12*28+6*56
    race['paired_vs_56_common'] = meanse(tr-half_score)
    # Dependence ablation: independent column permutations within each subject.
    # Re-use the same 1500 draw keys; report across-bank range, not a row-sampling CI.
    small = min(1500,reps)
    ss = search[:small,:main]
    support = {'original_gap': meanse((caches[main][1]/main-caches[main][2])[:small]),
               'original_corr': correlations(bank),'shuffle_gaps': [],'shuffle_corrs': []}
    for _ in range(12):
        y = bank.reshape(-1,14,K_ALL)
        a = rng.random(y.shape).argsort(axis=0)
        z = np.take_along_axis(y,a,axis=0).reshape(N,K_ALL)
        zs = z[ss].sum(axis=1)
        zj = choose(zs,panels[:small])
        v,_,_,_ = cell(z,zs,zj,main,np.full(small,tot.max()))
        support['shuffle_gaps'].append(v['gap'])
        support['shuffle_corrs'].append(correlations(z))
    halves=[]
    for b in np.split(bank,2):
        ds,_,dp=draw_design(rng,reps,len(b))
        bc=b[ds[:,:main]].sum(axis=1)
        bj=choose(bc,dp)
        hv,*_=cell(b,bc,bj,main,np.full(reps,b.sum(axis=0).max()))
        halves.append(hv)
    return {'N': N, 'reps': reps, 'subjects': subjects, 'tokens': tokens,
            'n_grid': N_GRID, 'k_grid': K_GRID,'primary_n':main,
            'candidate_accuracy': (tot/N).tolist(), 'uniform_guess_accuracy': chance,
            'grid': grid, 'primary_metrics':main_metrics,
            'fixed_budget':fixed,'race':race,'ablation':support,'halves':halves}


def simulate(reps=R_SIM):
    """Rows are iid, all columns fixed by their marginal p. The audit uses independent rows."""
    rng = np.random.default_rng(SIM_SEED)
    out = {}
    n0 = PRIMARY_N
    lo,hi = binomial_lookup(n0)
    for spread in (0.,.08):
        p = np.r_[.30+spread/2,np.linspace(.30,.30+spread,K_ALL-1)]
        threshold = ndtri(p)
        for rho in (0.,.5,.9):
            grid_raw = {(n,k): [] for n in N_GRID for k in K_GRID}
            na,cut = [],[]
            for a in range(0,reps,200):
                t = min(200,reps-a)
                z = rng.standard_normal((t,max(N_GRID),1))
                e = rng.standard_normal((t,max(N_GRID),K_ALL))
                x = np.sqrt(rho)*z+np.sqrt(1-rho)*e <= threshold
                r = np.arange(t)
                ps = np.column_stack((np.zeros(t,dtype=int),1+rng.random((t,K_ALL-1)).argsort(axis=1)))
                for n in N_GRID:
                    counts = x[:,:n].sum(axis=1)
                    for k in K_GRID:
                        panel = ps[:,:k]
                        j = choose(counts,panel)
                        w = counts[r,j]
                        v = p[j]
                        # Accuracy gap, held-out advantage, truth regret, naive-positive decision.
                        grid_raw[n,k].append(np.c_[w/n-v, v-p[0], p[panel].max(axis=1)-v,
                                                      w>counts[:,0]])
                        if (n,k) == (n0,K_ALL):
                            hv = rng.binomial(n,v)
                            na.append(np.vstack([w,v,hv]))
            grid = {}
            for (n,k),blocks in grid_raw.items():
                g,u,rg,win = np.concatenate(blocks).T
                win = win.astype(bool)
                grid[f'{n}/{k}']={'gap':meanse(g),'true_adv':meanse(u),'regret':meanse(rg),
                                  'leads':prop(win),'nonpositive':prop(u[win]<=0)}
            w,v,hv = np.concatenate(na,axis=1)
            hv = hv.astype(int)
            out[f'{spread:.2f}/{rho:.1f}'] = {'grid':grid,
                'intervals':{'naive':interval_metrics(w/n0,v,*wilson(w,n0)),
                             'uniform':interval_metrics(w/n0,v,*shifted_interval(w/n0,radius(n0,K_ALL))),
                             'audit':interval_metrics(hv/n0,v,lo[hv],hi[hv])}}
    return {'reps': reps, 'cases':out,'n_grid':N_GRID,'k_grid':K_GRID,'primary_n':n0}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=['real','sim'])
    ap.add_argument('--pred',default='results/predictions.csv')
    ap.add_argument('--items',default='data/items.csv')
    ap.add_argument('--out')
    ap.add_argument('--expected',type=int,default=560)
    args=ap.parse_args()
    start=time.perf_counter()
    if args.mode=='real':
        ans=real_results(*read_bank(args.pred,args.items,args.expected))
    else:
        ans=simulate()
    end=resource.getrusage(resource.RUSAGE_SELF)
    ans['resources']={'elapsed_s':time.perf_counter()-start,'cpu_s':end.ru_utime+end.ru_stime,
                      'max_rss_kib':end.ru_maxrss}
    out=Path(args.out or ('results/'+args.mode+'.json'))
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(ans, indent=2, allow_nan=False)+'\n')
    print(out, ans['resources'])


if __name__=='__main__':
    main()
