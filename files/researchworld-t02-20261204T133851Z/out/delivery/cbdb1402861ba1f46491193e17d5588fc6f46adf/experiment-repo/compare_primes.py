#!/usr/bin/env python3
"""Exploratory independent-block contrasts of the p59 and p31 timing effects."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from analyze import csvsave
from intervals import BOOTSTRAPS, BOOT_SEED


def analyze(results):
    a,b = (pd.read_csv(results/t/'case_effects.csv').query("variant == 'base'") for t in ('main','transfer'))
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED))
    output = []
    for name in ('native_width','scaled_width','policy_interaction'):
        left,right = (v[v.comparison==name].pivot(index='block',columns='metric',values='effect') for v in (a,b))
        # Independently resample the two prime-specific ensembles, keeping arms paired inside each p.
        i = rng.integers(0,len(left),(BOOTSTRAPS,len(left)))
        j = rng.integers(0,len(right),(BOOTSTRAPS,len(right)))
        for k in ('R_F','R_G','D','L_H'):
            x,y = (t[k].to_numpy() for t in (left,right))
            mu = float(y.mean()-x.mean())
            windows = y[j].mean(axis=1)-x[i].mean(axis=1)
            if np.ptp(windows) == 0:
                # A conservative projection of separate bounded mean intervals if both are constant.
                from intervals import basic
                w = 2*19950 if k=='D' else 19950
                v1,v2 = basic(x,(-w,w),.975),basic(y,(-w,w),.975)
                lo,hi = v2['lo']-v1['hi'],v2['hi']-v1['lo']
                ci = 'independent_bounded_projection_95'
            else:
                pl,ph = np.quantile(windows,[.025,.975])
                lo,hi = 2*mu-ph,2*mu-pl
                ci = 'independent_block_basic_bootstrap_95'
            output.append(dict(comparison=name,metric=k,estimate=mu,lo=lo,hi=hi,ci=ci,
                               p31_estimate=float(x.mean()),p59_estimate=float(y.mean()),n_p31=len(x),
                               n_p59=len(y),horizon=20000,cap=19950,units='updates'))
    csvsave(results/'prime_contrasts.csv',output)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    analyze(p.parse_args().results)
