"""Exact clique probabilities and an independently seeded compressed IID scale check."""
from __future__ import annotations
import argparse
from itertools import product
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import logsumexp
from scipy.stats import binom

from .estimators import affine_stats


def exact(b, t=.25):
    counts = np.arange(1,b)
    support = counts[(np.minimum(counts,b-counts)/(b-1)) >= t]
    logs = binom.logpmf(support,b,.5)
    # Stable even when almost/always invisible, and subtract the disjoint events where all counts agree.
    if not len(logs):
        return dict(b=b,t=t,log_p_invisible_node=-np.inf,p_invisible_node=0.,
                    p_invisible_transverse=0.,p_invisible_aligned=0.,p_invisible_and_estimable_node=0.)
    outside = np.setdiff1d(np.arange(b+1),support)
    po = np.exp(binom.logpmf(outside,b,.5)).sum()
    logp = logsumexp(logs) if po > .5 else np.log1p(-po)
    pnode = np.exp(b*logp)
    gap = max(0., b*logp - logsumexp(b*logs))
    return dict(b=b,t=t,log_p_invisible_node=b*logp,p_invisible_node=pnode,
                p_invisible_transverse=np.exp(logp),p_invisible_aligned=0.,
                p_invisible_and_estimable_node=pnode*(-np.expm1(-gap)))


def direct_check(b, t=.25):
    n = b*b
    bits = ((np.arange(1 << n, dtype=np.uint32)[:,None] >> np.arange(n,dtype=np.uint32)) & 1).astype(int)
    cuts = bits.reshape(-1,b,b)
    tot = cuts.sum(axis=2)[...,None]
    d = np.where(cuts, b-tot, tot)/(b-1)
    invisible = (d >= t).all(axis=(1,2))
    arm_est = np.ones_like(invisible)
    for a in (0,1):
        low = np.where(cuts == a,d,2).min(axis=(1,2))
        high = np.where(cuts == a,d,-1).max(axis=(1,2))
        arm_est &= (low < high) | ((low == 0.) & (high == 0.))
    v = exact(b,t)
    np.testing.assert_allclose([v['p_invisible_node'],v['p_invisible_and_estimable_node']],
                               [invisible.mean(),(invisible&arm_est).mean()], atol=2e-15)
    labels = np.unpackbits(np.arange(2**b,dtype=np.uint8)[:,None],axis=1)[:,-b:]
    for name, z in [('transverse',np.broadcast_to(labels[:,None,:],(len(labels),b,b))),
                    ('aligned',np.broadcast_to(labels[:,:,None],(len(labels),b,b)))]:
        cs = z.sum(axis=2)[...,None]
        u = np.where(z,b-cs,cs)/(b-1)
        np.testing.assert_allclose(v[f'p_invisible_{name}'], (u>=t).all(axis=(1,2)).mean(),atol=2e-15)


def scale(b, draws=4096):
    # n=b^2. Counts are independent across cliques and replicates.
    r = np.random.Generator(np.random.PCG64(np.random.SeedSequence([69002,b])))
    out = []
    for start in range(0,draws,256):
        t = r.binomial(b,.5,(min(256,draws-start),b))
        nv = np.stack((b-t,t),axis=1)
        u = np.stack((t,b-t),axis=1)/(b-1)
        nu = nv*u
        a,_,_,bb,status = affine_stats(nv.sum(-1),nu.sum(-1),(nu*u).sum(-1),(nu*u*u).sum(-1),
                                       (nv*(u>0)).sum(-1))
        bg = .6*np.square(np.where(nv>0,u,np.nan).min(where=nv>0,axis=-1,initial=1.)).sum(-1)
        bo = 1.2*bb.sum(-1)
        va = .25*a.sum(-1)
        for idx,(v,g,s,ok) in enumerate(zip(va,bg,bo,(status<2).all(1))):
            out.append(dict(b=b,n=b*b,draw=start+idx,estimable=ok,var_full=v,b_gap=g if ok else np.nan,b_ols=s,
                            lower=v+g*g if ok else np.nan,upper=v+s*s,width=s*s-g*g if ok else np.nan))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--scale',action='store_true')
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for b in (2,3,4):
        direct_check(b)
    sizes = sorted(set(range(2,33))|set(range(36,129,4))|set(range(136,257,8)))
    pd.DataFrame([exact(b) for b in sizes]).to_csv(args.out/'clique_exact.csv',index=False)
    if args.scale:
        s = pd.DataFrame([row for b in (16,80,320,1280,5120) for row in scale(b)])
        s.to_parquet(args.out/'clique_scale.parquet',index=False,compression='zstd')
        q = s.groupby('b').agg(n=('n','first'),scheduled=('estimable','size'),available=('estimable','sum'),
                               var_mean=('var_full','mean'),b_gap_mean=('b_gap','mean'),b_ols_mean=('b_ols','mean'),
                               lower_mean=('lower','mean'),upper_mean=('upper','mean'),width_mean=('width','mean'),
                               width_median=('width','median'),width_q95=('width', lambda x: x.quantile(.95)))
        q.to_csv(args.out/'clique_scale_summary.csv')


if __name__ == '__main__':
    main()
