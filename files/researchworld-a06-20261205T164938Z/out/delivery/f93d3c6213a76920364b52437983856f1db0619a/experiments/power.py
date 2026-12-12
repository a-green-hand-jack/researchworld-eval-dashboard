#!/usr/bin/env python3
"""Exact hypothetical audit power, independent of model scores and replay draws."""
import argparse
from fractions import Fraction
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from audit import ALPHA, allocation, budget_ladder, hg_table

RATES = tuple(map(Fraction,('.25','.50')))
CONTRASTS = tuple(map(Fraction,('0','.40')))
THRESHOLDS = tuple(map(Fraction,('0','.02')))
MARGINS = tuple(map(Fraction,('-.02','0','.02','.05')))


def counts(M,rate,contrast,threshold,margin):
    B = round(rate*M)
    W = min(M,max(0,B+(int(threshold*M) if margin==0 else round((threshold+margin)*M))))
    x = round(B*(Fraction(W,M)+Fraction(M-B,M)*contrast))
    s1 = min(B,W,max(0,W-(M-B),x))
    return B,W-s1,s1


def power(M, m, B, s0,s1,threshold):
    null = B + int(threshold*M)
    lo,_ = hg_table(M,m,ALPHA)
    crit = np.searchsorted(lo,null,side='right')
    direct = hypergeom.sf(crit-1,M,s0+s1,m)
    m0,m1 = allocation(M,B,m)
    lb0,_ = hg_table(M-B,m0,ALPHA/2)
    lb1,_ = hg_table(B,m1,ALPHA/2)
    crit1 = np.searchsorted(lb1,null-lb0,side='right')
    allocated = hypergeom.pmf(np.arange(m0+1),M-B,s0,m0) @ hypergeom.sf(crit1-1,B,s1,m1)
    return float(np.clip(direct,0.,1.)),float(np.clip(allocated,0.,1.))


def scan(M,grid):
    budgets = budget_ladder(M)
    if grid:
        budgets = sorted({*budgets,*(round(Fraction(i*M,grid)) for i in range(1,grid) if 2<=round(Fraction(i*M,grid))<M)})
    for rate,contrast,threshold,margin in product(RATES,CONTRASTS,THRESHOLDS,MARGINS):
        B,s0,s1 = counts(M,rate,contrast,threshold,margin)
        for m in budgets:
            srs,allocated = power(M,m,B,s0,s1,threshold)
            yield dict(M=M,m=m,budget_fraction=m/M,empirical_ladder=m in budget_ladder(M),
                       b_rate=float(rate),contrast=float(contrast),tau=float(threshold),margin=float(margin),
                       B=B,W0=s0,W1=s1,actual_gain=(s0+s1-B)/M,
                       direct_srs=srs,allocated=allocated)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--M', type=int,required=True)
    p.add_argument('--grid',type=int,default=40)
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    df = pd.DataFrame(scan(a.M,a.grid))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(a.out,index=False)
    for method in ('direct_srs','allocated'):
        for (d,c),tab in df.groupby(['margin','contrast']):
            if d<=0:
                continue
            worst = tab.groupby('m')[method].min()
            achieved = worst[worst>=.8]
            print(method,d,c,'min 80% budget over rates/tau',int(achieved.index[0]) if len(achieved) else None)


if __name__=='__main__':
    main()
