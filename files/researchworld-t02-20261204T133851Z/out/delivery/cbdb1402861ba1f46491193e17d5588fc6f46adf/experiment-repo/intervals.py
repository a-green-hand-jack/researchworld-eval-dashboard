"""Locked uncertainty for independent blocks (never treating pairs/evals as iid)."""
import math

import numpy as np
from scipy.stats import beta

BOOTSTRAPS, BOOT_SEED = 20000, 904364


def cp(k, n, level=.95):
    if not n:
        return 0., 1.
    a = (1-level)/2
    return (float(beta.ppf(a,k,n-k+1)) if k else 0.,
            float(beta.ppf(1-a,k+1,n-k)) if k<n else 1.)


def paired_binary(x):
    """x = paired right minus left binary differences. Bound q*(2*r-1)."""
    n = len(x)
    assert n and set(x).issubset({-1,0,1})
    plus, minus = np.count_nonzero(x==1), np.count_nonzero(x==-1)
    discordant = plus + minus
    qa = cp(discordant,n,.975)
    ra = cp(plus,discordant,.975)
    support = [q*(2*r-1) for q in qa for r in ra]
    return dict(lo=min(support),hi=max(support),plus=int(plus),minus=int(minus),
                ci='paired_CP_projection_95')


def draws(x):
    r = np.random.Generator(np.random.PCG64(BOOT_SEED))
    pick = r.integers(0,len(x),size=(BOOTSTRAPS,len(x)))
    return np.mean(x[pick],axis=1)


def basic(x, support=None, level=.95):
    n = len(x)
    assert n
    mu = float(x.mean())
    a = (1-level)/2
    if n>1 and np.max(x)>np.min(x):
        blo,bhi = np.quantile(draws(x),[a,1-a])
        lim = [2*mu-bhi,2*mu-blo]
        method = 'paired_basic_bootstrap'
    elif support is not None and np.isfinite(support).all():
        b = (support[1]-support[0])*math.sqrt(math.log(1/a)/(2*n))
        lim = [mu-b,mu+b]
        method = 'bounded_Hoeffding_constant'
    else:
        return dict(lo=None,hi=None,ci='constant_no_finite_support')
    if support is not None:
        lim = [max(lim[0],support[0]),min(lim[1],support[1])]
    return dict(lo=float(lim[0]),hi=float(lim[1]),ci=f'{method}_{level:.6g}')


def simultaneous(x, supports):
    """Centered bootstrap maximum error standardized by original SE (fixed)."""
    n,k = x.shape
    assert n
    if n<2 or (np.ptp(x,axis=0)==0).any():
        return [dict(item, ci='simultaneous_Bonferroni_95:'+item['ci'])
                for item in (basic(x[:,j],supports[j],level=1-.05/k) for j in range(k))]
    se = x.std(axis=0,ddof=1)/math.sqrt(n)
    mu = x.mean(axis=0)
    crit = np.quantile(np.max(np.abs(draws(x)-mu)/se,axis=1),.95)
    out = []
    for l,h,s in zip(mu-crit*se,mu+crit*se,supports):
        if s is not None:
            l,h = max(l,s[0]),min(h,s[1])
        out.append(dict(lo=float(l),hi=float(h),ci='simultaneous_paired_max_standardized_95'))
    return out


def effect_meta(x, n_intended, support):
    n = len(x)
    estimate = float(x.mean()) if n else None
    sd = float(x.std(ddof=1)) if n>1 else None
    out = dict(estimate=estimate,sd=sd,n=n,n_intended=n_intended,
               sample_min=float(x.min()) if n else None,sample_max=float(x.max()) if n else None)
    if support is not None and n != n_intended and n_intended:
        out['fixed_N_min_mean'] = (float(x.sum())+(n_intended-n)*support[0])/n_intended
        out['fixed_N_max_mean'] = (float(x.sum())+(n_intended-n)*support[1])/n_intended
    return out
