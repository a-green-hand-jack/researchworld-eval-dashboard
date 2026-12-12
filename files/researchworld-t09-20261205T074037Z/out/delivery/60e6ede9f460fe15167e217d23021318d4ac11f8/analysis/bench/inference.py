"""Paired fixed-graph Monte Carlo summaries; draws, never vertices, are independent."""
from __future__ import annotations

import numpy as np
from scipy.stats import beta, norm


def stratified(groups, root=False, signs=None, ci=.95):
    """Equal mean of graph means, then optional root per column and signed sum.

    Compute the Monte Carlo SE of the signed sum with its paired delta influence
    separately in each graph. Complete-row restriction precedes calling this.
    """
    ng = len(groups)
    k = len(groups[0][0]) if len(groups[0]) else groups[0].shape[1]
    signs = np.ones(k) if signs is None else np.asarray(signs)
    if any(len(g)==0 for g in groups):
        return dict(levels=np.full(k,np.nan),diff=np.nan,lo=np.nan,hi=np.nan,halfwidth=np.nan,se=np.nan)
    # Extended exponent range for exact-HT losses (zero/typical rare exposure alone is not inference).
    gmeans = np.stack([g.mean(axis=0,dtype=np.longdouble) for g in groups])
    mu = gmeans.mean(axis=0)
    if root:
        levels = np.sqrt(mu)
        deriv = np.divide(.5,levels,out=np.zeros_like(levels),where=levels>0)
    else:
        levels = mu
        deriv = np.ones_like(mu)
    delta = levels@signs
    se = np.sqrt(sum(np.var((g-m)@(signs*deriv),ddof=1)/len(g) for g,m in zip(groups,gmeans)))/ng if all(len(g)>1 for g in groups) else np.nan
    h = norm.ppf((1+ci)/2)*se
    return dict(levels=np.asarray(levels,dtype=float),diff=float(delta),lo=float(delta-h),hi=float(delta+h),halfwidth=float(h),se=float(se))


def loss(err):
    err = np.asarray(err,dtype=np.longdouble)
    return np.square(err)


def exact_binomial(k,n,ci=.95):
    if not n:
        return np.nan,np.nan
    a = (1-ci)/2
    return ((float(beta.ppf(a,k,n-k+1)) if k else 0.),
            (float(beta.ppf(1-a,k+1,n-k)) if k<n else 1.))


def root_diff(groups, ci=.95, signs=(1,-1)):
    a = stratified(groups,root=True,signs=signs,ci=ci)
    b = stratified(groups,signs=signs,ci=ci)
    return dict(left=float(a['levels'][0]),right=float(a['levels'][1]),
                **{k:a[k] for k in ('diff','lo','hi','halfwidth','se')},level_ci=ci,
                left_mse=float(b['levels'][0]),right_mse=float(b['levels'][1]),
                delta_mse=b['diff'],delta_mse_lo=b['lo'],delta_mse_hi=b['hi'])
