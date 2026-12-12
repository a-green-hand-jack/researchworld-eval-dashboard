"""Pilot-only Monte Carlo planning; never read primary data here."""
import argparse
import math
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import (CORE, CURVATURE, MAX_PRIMARY, MIN_PRIMARY, PHASE, PILOT, SIGMA, STRESS,
                     factual_for, methods_for, panel)

Z95 = norm.ppf(.975)
HALF_WIDTH = {'bias': .025, 'mse': .05, 'rate': .015, 'factual_mse': .05}


def means(x):
    return np.nanmean(x) if np.isfinite(x).any() else np.nan


def influence(x):
    ok = np.isfinite(x)
    if not np.any(ok):
        return np.full_like(x, np.nan)
    return np.where(ok, (x-means(x))/ok.mean(), 0.)


def pilot_rate_sd(x):
    eligible = np.isfinite(x)
    p = means(x)
    n = int(eligible.sum())
    if n == 0:
        return np.inf
    if p in (0., 1.):
        # Wilson 95% envelope for rate variance when the empirical variance degenerates.
        near = min(.5, Z95**2/(n+Z95**2))
        return np.sqrt(near*(1-near)/eligible.mean())
    return np.sqrt(p*(1.-p)/eligible.mean())


def pilot_difference_sd(x, y, rate=False):
    if not np.isfinite(x).any() or not np.isfinite(y).any():
        return np.inf
    if rate and (means(x) in (0., 1.) or means(y) in (0., 1.)):
        return pilot_rate_sd(x)+pilot_rate_sd(y)
    return np.std(influence(x)-influence(y), ddof=1)


def plan_graph(spec, shard):
    geometry = pd.read_parquet(shard/f'{spec.name}.geometry.parquet')
    out = pd.read_parquet(shard/f'{spec.name}.outcomes.parquet')
    method_of = {r: methods_for(spec, r) for r in out.response.unique()}
    G = {d: x.sort_values('rep') for d, x in geometry.groupby('design')}
    Y = {(d, r): x.sort_values('rep') for (d, r), x in out.groupby(['design', 'response'])}
    assert all(len(x) == PILOT and np.array_equal(x.rep, np.arange(PILOT)) for x in [*G.values(), *Y.values()])
    records = []

    def add(label, metric, x, y=None, mask=None):
        x = np.asarray(x, dtype=float)
        if y is not None:
            y = np.asarray(y, dtype=float)
        if mask is not None:
            x = np.where(mask, x, np.nan)
            if y is not None:
                y = np.where(mask, y, np.nan)
        x_ok = int(np.isfinite(x).sum())
        y_ok = int(np.isfinite(y).sum()) if y is not None else None
        sd = pilot_difference_sd(x, y, rate=(metric == 'rate')) if y is not None else (
            pilot_rate_sd(x) if metric == 'rate' else (np.std(influence(x), ddof=1) if x_ok else np.inf))
        enough = min(x_ok, x_ok if y_ok is None else y_ok) >= 20
        need = int(math.ceil((Z95*sd/HALF_WIDTH[metric])**2)) if enough and np.isfinite(sd) else None
        records.append(dict(contrast=label, metric=metric, valid_x=x_ok, valid_y=y_ok,
                            pilot_sd=float(sd) if np.isfinite(sd) else None, suggested=need))

    if spec.family == 'linked':
        for design, g in G.items():
            add(f'{design}:support_event', 'rate', g.support_event)
        extra = []
    else:
        a, s = [G[d] for d in ('aligned', 'shuffled')]
        add('aligned-minus-shuffled:affine_success', 'rate', a.U.notna(), s.U.notna())
        add('aligned-minus-shuffled:geometry_mse_at_M4', 'mse', a.upper_mse, s.upper_mse)
        for r in CORE:
            a, s = [Y[(d, r)] for d in ('aligned', 'shuffled')]
            ae, se = [(x.est_affine-x.truth).to_numpy() for x in (a, s)]
            both = np.isfinite(ae+se)
            for metric, x, y in (('bias', ae, se), ('mse', ae**2, se**2)):
                add(f'aligned-minus-shuffled:{r}:own-success', metric, x, y)
                add(f'aligned-minus-shuffled:{r}:joint-success', metric, x, y, both)
        for (d, r), y in Y.items():
            if r not in CORE+STRESS:
                continue
            for interval in ('plain', 'honest'):
                add(f'{d}:{r}:{interval}_coverage', 'rate', y[f'{interval}_coverage'])
            ae = (y.est_affine-y.truth).to_numpy()
            for alt in ('quadratic', 'boost', 'snipe1', 'snipe3', 'map_oracle', 'slope_oracle', 'dim'):
                if alt not in method_of[r]:
                    continue
                be = (y[f'est_{alt}']-y.truth).to_numpy()
                both = np.isfinite(be+ae)
                add(f'{d}:{r}:{alt}-minus-affine', 'mse', be**2, ae**2, both)
                if alt in ('map_oracle', 'slope_oracle'):
                    add(f'{d}:{r}:{alt}-minus-affine', 'bias', be, ae, both)
                if factual_for(spec, r) and alt in ('dim', 'quadratic', 'boost', 'map_oracle'):
                    f0, f1 = [y[f'factual_{m}'].to_numpy() for m in ('affine', alt)]
                    mask = both & np.isfinite(f1+f0)
                    add(f'{d}:{r}:{alt}-minus-affine:held-out', 'factual_mse', f1, f0, mask)
        # Only add bracketing outcome arms if the pilot suggests a crossover with
        # opposing signed component differences each > 1 pilot SE; use no outcomes.
        aa, ss = [G[d] for d in ('aligned', 'shuffled')]
        u1, u0 = [g.U.to_numpy() for g in (aa, ss)]
        t1, t0 = [g['T'].to_numpy()**2 for g in (aa, ss)]
        du, dt = means(u1)-means(u0), means(t1)-means(t0)
        se_u = pilot_difference_sd(u1, u0)/np.sqrt(PILOT)
        se_t = pilot_difference_sd(t1, t0)/np.sqrt(PILOT)
        extra = []
        if du*dt < 0 and abs(du) > se_u and abs(dt) > se_t:
            crossing = np.sqrt(-du/dt)
            if .125 < crossing < 16.:
                extra = [round(x*SIGMA, 5) for x in (crossing/2., crossing*2.) if abs(x*SIGMA-CURVATURE) > 1e-4]
    cap = any(x['suggested'] is None or x['suggested'] > MAX_PRIMARY for x in records)
    need = max((x['suggested'] or MAX_PRIMARY for x in records), default=MIN_PRIMARY)
    return dict(repeats=max(MIN_PRIMARY, min(MAX_PRIMARY, need)), cap_hit=cap, extra_curvatures=extra,
                precision_diagnostics=records)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot-dir', type=Path, required=True)
    p.add_argument('--plan', type=Path, required=True)
    args = p.parse_args()
    plan = dict(pilot_seed=PHASE['pilot'], primary_seed=PHASE['primary'], pilot_repeats=PILOT,
                min_primary=MIN_PRIMARY, max_primary=MAX_PRIMARY, target_half_width=HALF_WIDTH,
                graphs={g.name: plan_graph(g, args.pilot_dir) for g in panel()})
    args.plan.parent.mkdir(parents=True, exist_ok=True)
    args.plan.write_text(json.dumps(plan, indent=2, allow_nan=False)+'\n')
    for g, v in plan['graphs'].items():
        print(g, v['repeats'], v['cap_hit'], v['extra_curvatures'])


if __name__ == '__main__':
    main()
