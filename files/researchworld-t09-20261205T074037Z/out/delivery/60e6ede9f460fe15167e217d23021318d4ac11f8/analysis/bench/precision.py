"""Pilot-only paired precision sizing (no fit sign/direction decisions)."""
from __future__ import annotations

import argparse
from math import ceil
from pathlib import Path
import json

import numpy as np
import pandas as pd

from .graphs import SPECS, write_json
from .inference import root_diff, loss

PAIRS = [('win','full'), ('win','cvwin'), ('mix','full'), ('mix','win'), ('mix','cvwin'),
         ('win','flex'), ('win','rich'), ('rich','full'), ('flex','full')]
DGP_PRECISION = ('affine','opposite','same')
DESIGNS = ('node','aligned','shuffled')
CAP = 4000
PRECISION = .025


def ordinary(v,dgp,method):
    d = v[v.dgp==dgp].sort_values('draw')
    return loss(d[method+'_est'].to_numpy(float)-d.truth.to_numpy(float))


def bump_pair_loses(v):
    return (ordinary(v,'bump_plus','full')+ordinary(v,'bump_minus','full'))/2


def fit_arrays(e):
    a = {d:e[e.design==d] for d in DESIGNS}
    yield ('aligned_minus_shuffled_bumps', np.column_stack([bump_pair_loses(a[d]) for d in ('aligned','shuffled')]), (1,-1))
    for design, t in a.items():
        for dgp in DGP_PRECISION:
            for f,g in PAIRS[:5]:
                yield (f'{design}_{dgp}_{f}_minus_{g}',np.column_stack([ordinary(t,dgp,m) for m in (f,g)]),(1,-1))
        yield (f'{design}_curvature_interaction', np.column_stack([ordinary(t,d,m) for d in ('opposite','affine') for m in ('win','full')]), (1,-1,-1,1))


def clean(x):
    return x[np.isfinite(x).all(1)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a = p.parse_args()
    rows = []
    counts = {}
    runtime = {}
    for spec in SPECS:
        if not spec.core:
            counts[spec.name]=1000
            continue
        path = a.pilot/spec.name/'000000'
        run = json.loads((path/'run.json').read_text())
        e = pd.read_parquet(path/'estimates.parquet')
        assert run['draws']==200 and run['stage']=='pilot' and e.draw.nunique()==200
        max_req = 0
        runtime[spec.name] = dict(wall_s=run['wall_s'],process_cpu_s=run['process_cpu_s'],pilot_revision=run['revision'])
        for name,data,signs in fit_arrays(e):
            ci = .975 if spec.name=='stanford3' and name=='aligned_minus_shuffled_bumps' else .95
            both = clean(data)
            fit = root_diff([both],ci=ci,signs=signs)
            h = fit['halfwidth']
            req = run['draws']*(h/PRECISION)**2 if np.isfinite(h) else None
            max_req = max(max_req,req or 0.)
            rows.append(dict(graph=spec.name,contrast=name,level_ci=ci,pilot_scheduled=len(data),pilot_available=len(both),
                         pilot_halfwidth=(h if np.isfinite(h) else None), forecast_draws=(ceil(req) if req is not None else None)))
        counts[spec.name] = min(CAP, 200*ceil(max(1000,1.2*max_req)/200))
    a.out.mkdir(parents=True,exist_ok=True)
    write_json(a.out/'counts.json',dict(confirm_draws=counts,pilot_runtime=runtime,cap_per_core_graph=CAP,precision_fit_halfwidth=PRECISION,
                                     overlap_pairs_per_core_graph=4096,scope_draws_per_graph=1000,pilot_draws_per_graph=200))
    df = pd.DataFrame(rows)
    df['planned_draws'] = df.graph.map(counts)
    df['predicted_confirm_halfwidth'] = df.pilot_halfwidth*np.sqrt(df.pilot_scheduled/df.planned_draws)
    df.to_csv(a.out/'pilot_precision.csv',index=False)
    print(json.dumps(counts,indent=2))


if __name__ == '__main__':
    main()
