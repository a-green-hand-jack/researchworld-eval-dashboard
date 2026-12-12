"""Run modally independent, coupled single-assignment replications and write shards."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import (CURVATURE, KNOT, N_BINS, PHASE, PILOT, SIGMA, factual_for, methods_for,
                     m_bound, panel, responses, rng, truth, truth_function)
from .estimators import arm_geometry, boost_1d, fit_methods, geom_metrics, snipe_weights
from .graphs import fetch_snap, make_designs

Z95 = norm.ppf(.975)


def store(parquet, rows):
    p = Path(parquet)
    temporary = p.with_name(p.name+'.tmp')
    pd.DataFrame(rows).to_parquet(temporary, index=False, compression='zstd')
    temporary.replace(p)


def run_graph(spec, phase, dest, snap_path, repetitions, extra):
    start = time.monotonic()
    if phase == 'primary':
        extra = [f'quadratic_m{x:.8g}' for x in extra]
    else:
        extra = []
    design_objects = make_designs(spec, snap_path)
    geom_rows, outcome_rows, information = [], [], []
    counts = np.zeros((len(design_objects), 2, N_BINS+1), dtype=np.int64)
    all_responses = responses(spec, extra)
    method_sets = {r: methods_for(spec, r) for r in all_responses}
    d = design_objects[0].degree
    score = np.log1p(d)
    score = (score-score.mean())/(score.std() or 1.)
    two_step = 'wrong_map' in all_responses
    forecasts = any(factual_for(spec, r) for r in all_responses)
    for rep in range(repetitions):
        noise = rng(PHASE[phase], spec.idx, rep, 1).normal(0, SIGMA, spec.n)
        for j, design in enumerate(design_objects):
            cluster_key = 2 if design.name == 'node' else 3
            coins = rng(PHASE[phase], spec.idx, rep, cluster_key).integers(0, 2, design.units, dtype=np.int32)
            z, q, full, blend = design.exposure(coins, two_step=two_step)
            if forecasts:
                test_coins = rng(PHASE[phase], spec.idx, rep, cluster_key+2).integers(0, 2, design.units, dtype=np.int32)
                zt, qt, _, blendt = design.exposure(test_coins, two_step=two_step)
            split = [z == a for a in (0, 1)]
            geom = [arm_geometry(q[ix], quadratic=spec.full) for ix in split]
            g = geom_metrics(geom, SIGMA, CURVATURE)
            keys = dict(graph=spec.name, design=design.name, rep=rep)
            row = dict(keys, **g, max_q=q.max(), q_mean=q.mean(), support_event=bool(q.max() <= KNOT))
            binned = np.minimum((q*N_BINS).astype(np.int64), N_BINS-1)
            binned[full] = N_BINS
            for a, ix in enumerate(split):
                local_q = q[ix]
                counts[j, a] += np.bincount(binned[ix], minlength=N_BINS+1)
                row.update({f'n{a}': int(ix.sum()), f'full{a}': int(full[ix].sum()),
                            f'q_min{a}': local_q.min() if len(local_q) else np.nan,
                            f'q_max{a}': local_q.max() if len(local_q) else np.nan,
                            f'q_mean{a}': local_q.mean() if len(local_q) else np.nan,
                            f'q_sd{a}': local_q.std() if len(local_q) else np.nan,
                            f'affine_arm{a}': geom[a].status})
            weights = snipe_weights(design, coins)
            row.update(snipe1_conditional_offset_mse=SIGMA**2*(weights[0]@weights[0]),
                       snipe3_conditional_offset_mse=SIGMA**2*(weights[1]@weights[1]))
            geom_rows.append(row)
            yy, estimates = {}, {}
            for response, methods in method_sets.items():
                mu = truth_function(response, z, q, blend, score)
                y = mu + noise
                factual = None
                if factual_for(spec, response):
                    factual = (zt, qt, blendt, truth_function(response, zt, qt, blendt, score))
                values = fit_methods(methods, y, z, q, full, design.k, geom, weights, blend, score, factual)
                tau = truth(response)
                row = dict(keys, response=response, truth=tau, curvature_cap=m_bound(response))
                for method, (estimate, status, pmse) in values.items():
                    row.update({f'est_{method}': estimate, f'status_{method}': status, f'factual_{method}': pmse})
                a0, a1 = [arm.endpoint for arm in geom]
                if a0 is None or a1 is None:
                    row.update(noiseless_affine_error=np.nan, affine_conditional_mse=np.nan,
                               plain_coverage=np.nan, honest_coverage=np.nan, plain_width=np.nan, honest_width=np.nan)
                else:
                    ne = a1@mu[split[1]]-a0@mu[split[0]]-tau
                    error = values['affine'][0]-tau
                    naive_h = Z95*np.sqrt(g['V'])
                    honest_h = naive_h+m_bound(response)*g['T']
                    row.update(noiseless_affine_error=ne, affine_conditional_mse=g['V']+ne**2,
                               plain_coverage=float(abs(error) <= naive_h), honest_coverage=float(abs(error) <= honest_h),
                               plain_width=2*naive_h, honest_width=2*honest_h)
                outcome_rows.append(row)
                if spec.family == 'linked':
                    yy[response] = y
                    estimates[response] = row['est_affine']
            if spec.family == 'linked':
                information.append(dict(keys, knot=KNOT, support_event=q.max() <= KNOT,
                                        max_q=q.max(), max_observed_difference=np.max(abs(yy['bump_plus']-yy['bump_minus'])),
                                        estimate_minus=estimates['bump_minus'], estimate_plus=estimates['bump_plus'],
                                        truth_minus=truth('bump_minus'), truth_plus=truth('bump_plus')))
    exposure = []
    for j, design in enumerate(design_objects):
        for a in (0, 1):
            total = int(counts[j, a].sum())
            for b, count in enumerate(counts[j, a]):
                exposure.append(dict(graph=spec.name, design=design.name, arm=a, bin=b, exact_full=(b == N_BINS),
                                     lo=b/N_BINS, hi=min((b+1)/N_BINS, 1.), count=int(count),
                                     arm_node_draws=total, total_draws=repetitions))
    store(dest/f'{spec.name}.geometry.parquet', geom_rows)
    store(dest/f'{spec.name}.outcomes.parquet', outcome_rows)
    store(dest/f'{spec.name}.exposure.parquet', exposure)
    store(dest/f'{spec.name}.topology.parquet', [design.info for design in design_objects])
    if information:
        store(dest/f'{spec.name}.information.parquet', information)
    elapsed = time.monotonic()-start
    meta = dict(spec=asdict(spec), phase=phase, phase_seed=PHASE[phase], repetitions=repetitions,
                responses=all_responses, elapsed_seconds=elapsed)
    (dest/f'{spec.name}.json').write_text(json.dumps(meta, indent=2).replace('NaN', 'null')+'\n')
    return spec.name, repetitions, elapsed


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase', choices=('pilot', 'primary', 'smoke'), required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--snap', type=Path, default=Path('data/facebook_combined.txt.gz'))
    p.add_argument('--graphs', nargs='+', default=['all'], help='space-separated graph IDs (default all)')
    p.add_argument('--workers', type=int, default=1)
    p.add_argument('--plan', type=Path, help='required primary repeat-count plan generated from pilot')
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    graphs = panel() if args.graphs == ['all'] else [g for g in panel() if g.name in args.graphs]
    if not graphs or args.graphs != ['all'] and set(args.graphs) != {g.name for g in graphs}:
        p.error('unknown graphs')
    if any(g.family == 'snap' for g in graphs):
        fetch_snap(args.snap)
    plan = None
    if args.phase == 'primary':
        if args.plan is None:
            p.error('--plan is required for primary runs')
        plan = json.loads(args.plan.read_text())['graphs']
    # Compile in the parent before starting workers (avoid repeated identical JIT compilation).
    boost_1d(np.array([.5, 1.]), np.array([8, 8]), np.ones(2), np.ones(1))
    def run_args(g):
        repeats = plan[g.name]['repeats'] if plan is not None else (PILOT if args.phase == 'pilot' else 4)
        extra = plan[g.name]['extra_curvatures'] if plan is not None else []
        return (g, args.phase, args.output, args.snap, repeats, extra)
    if args.workers == 1:
        for g in graphs:
            print(*run_graph(*run_args(g)), 'seconds', flush=True)
    else:
        from concurrent.futures import as_completed
        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            for future in as_completed([executor.submit(run_graph, *run_args(g)) for g in graphs]):
                print(*future.result(), 'seconds', flush=True)


if __name__ == '__main__':
    main()
