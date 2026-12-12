"""Fresh local single-instance CPU timings. No per-case cache or prediction proxy."""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from audit.config import CAP_MULTIPLES, CHECK_TOL, METHODS, MODELS, rng
from audit.estimators import RankCheckedKernel, kernel, leverage, permutation
from audit.game import ExactTree, Scorer, direct, shap_from_values
from audit.outcomes import scores, signed_reason
from audit.study import cpu_model, get_state, run_seed
from audit.summarize import quantiles


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    end = clock()
    return tuple((a - b) / 1e9 for a, b in zip(end, start))


def setup(method, model, kind, bg, scorer):
    if method == 'structural_exact':
        return ExactTree(model, kind, bg)
    if method == 'kernel':
        return RankCheckedKernel(scorer, bg, link='identity')
    return float(scorer(bg).mean())


def estimate(method, state, x, bg, scorer, k, seed):
    if method == 'structural_exact':
        return state(x), 'ok', None, None
    if method == 'kernel':
        out = kernel(state, x, k, seed)
    else:
        v1 = scorer(x[None])[0]
        evaluate = lambda ids: direct(scorer, x, bg, ids)
        if method == 'blackbox_exact':
            masks = np.arange(1, (1 << len(x)) - 1)
            v = np.r_[state, evaluate(masks), v1]
            return shap_from_values(v, len(x)), 'ok', len(masks), len(masks)
        if method == 'leverage':
            out = leverage(evaluate, state, v1, len(x), k, seed)
        else:
            out, a, b = permutation(evaluate, state, v1, len(x), k, seed)
            # Full permutation timing includes the same-output split diagnostic.
            scores(a.phi.reshape(1, 1, -1), b.phi.reshape(1, 1, -1), out.phi.reshape(1, 1, -1))
    return out.phi, out.status, len(out.masks), len(np.unique(out.masks))


def trial(fits, mode, cell, n):
    D, model, kind = get_state(fits, cell)
    ids = D['test' if mode == 'test' else 'pilot'][:n]
    bkg = D['X'][D['bg']]
    d, B = bkg.shape[1], len(bkg)
    dataset = cell.split('-')[0]
    conditions = [(method, (d - 1) * q) for method in METHODS for q in CAP_MULTIPLES]
    special = []
    if kind != 'mlp':
        special.append('structural_exact')
    if dataset == 'acs':
        special.append('blackbox_exact')
    conditions.extend((m, None) for m in special)
    methods = tuple(dict.fromkeys(m for m, k in conditions))
    warm_state = dict()
    warm_setup = []
    for method in methods:
        sc = Scorer(model, kind)
        start = clock()
        warm_state[method] = (sc, setup(method, model, kind, bkg, sc))
        dw, dc = elapsed(start)
        warm_setup.append(dict(cell=cell, method=method, warm_setup_wall_s=dw, warm_setup_cpu_s=dc,
                               background_setup_rows=B))
    # One engineering inference per method conditions the numerical library/JIT but never uses a test case.
    # The timers do not include OS process creation or JIT compilation, even for cold instances.
    px = D['X'][D['pilot'][-1]]
    for method, k in conditions:
        f, state = warm_state[method]
        seed = run_seed('pilot', cell, -1, k, method, 0, 'full') if k else None
        estimate(method, state, px, bkg, f, k, seed)
    jobs = [(pos, method, k, thermal) for pos in range(len(ids)) for method, k in conditions
            for thermal in ('warm', 'cold')]
    order = rng('timing_order', mode, cell).permutation(len(jobs))
    results = []
    for j in order:
        pos, method, k, thermal = jobs[j]
        raw = int(D['raw_ids'][ids[pos]])
        x = D['X'][ids[pos]]
        exact = method.endswith('_exact')
        structural = method == 'structural_exact'
        seed = None if exact else run_seed(mode, cell, raw, k, method, 0, 'full')
        limit_interiors = k if k is not None else (1 << d) - 2
        row_limit = B * (limit_interiors + (thermal == 'cold')) + 1
        if thermal == 'warm':
            f, state = warm_state[method]
        else:
            f = None
        start = clock()
        if thermal == 'cold':
            f = Scorer(model, kind)
            state = setup(method, model, kind, bkg, f)
            setup_wall_s, setup_cpu_s = elapsed(start)
            rows0 = 0
        else:
            setup_wall_s, setup_cpu_s = None, None
            rows0 = f.rows
        f.row_cap = rows0 + row_limit if not structural else None
        phi, status, slots, distinct = estimate(method, state, x, bkg, f, k, seed)
        label = int(signed_reason(phi))
        wall, cpu = elapsed(start)
        f.row_cap = None
        rows = None if structural else f.rows - rows0
        if not structural:
            assert rows == B * (slots + (thermal == 'cold')) + 1, (method, thermal, rows, slots)
        results.append(dict(cell=cell, dataset=dataset, case_id=raw, position=pos, method=method, k=k,
                            timing_order=int(len(results)), regime=thermal, wall_s=wall, cpu_s=cpu,
                            setup_wall_s=setup_wall_s, setup_cpu_s=setup_cpu_s,
                            status=status, reason=label, phi=phi, active_slots=slots, distinct_masks=distinct,
                            actual_predictor_rows=rows, row_limit=row_limit if not structural else None,
                            logical_cold_row_cap=None if exact else B * (k + 1) + 1,
                            access='tree internals' if structural else 'prediction only',
                            background_setup_rows=B if thermal == 'cold' else 0))
    for i in range(len(ids)):
        sub = [row for row in results if row['position'] == i]
        by_key = {(row['method'], row['k'], row['regime']): row for row in sub}
        for method, k in conditions:
            a, b = [by_key[(method, k, t)] for t in ('warm', 'cold')]
            assert a['status'] == b['status'] and a['reason'] == b['reason']
            assert np.allclose(a['phi'], b['phi'], atol=CHECK_TOL, rtol=0, equal_nan=True)
    return pd.DataFrame(results), warm_setup


def collect(timing_root, summaries, datasets, out):
    """Validate against offline vectors for exactly the scheduled live seed; summarise."""
    timings, warm_init, timing_runs = [], [], []
    for cell in MODELS:
        folder = timing_root / cell
        r = json.loads((folder / 'complete.json').read_text())
        timing_runs.append(r)
        warm_init.extend(r['warm_setup'])
        frame = pd.read_parquet(folder / 'timings.parquet')
        assert frame.shape[0] == r['n_episodes']
        if r['mode'] == 'test':
            support = datasets.loc[datasets.cell == cell].set_index('case_id')
            repeats = pd.read_parquet(summaries / f'episodes-{cell}.parquet',
                                      columns=['case_id', 'estimator', 'k', 'replicate', 'full_phi', 'full_status'])
            repeats = repeats.loc[repeats.replicate == 0].set_index(['case_id', 'estimator', 'k'])
            for rec in frame.itertuples(index=False):
                if rec.method.endswith('_exact'):
                    target = support.loc[rec.case_id, 'exact']
                    assert rec.status == 'ok'
                else:
                    compare = repeats.loc[rec.case_id, rec.method, int(rec.k)]
                    target = compare['full_phi']
                    assert (rec.status == 'ok') == (compare['full_status'] == 0)
                assert np.allclose(rec.phi, target, atol=CHECK_TOL, rtol=0, equal_nan=True), \
                    ('live/offline mismatch', rec.cell, rec.case_id, rec.method, rec.k, rec.regime)
        timings.append(frame)
    frame = pd.concat(timings, ignore_index=True)
    report = []
    for (cell, method, k, regime), g in frame.groupby(['cell', 'method', 'k', 'regime'], dropna=False):
        assert g.case_id.nunique() == len(g)
        row = dict(cell=cell, method=method, k=None if pd.isna(k) else int(k), regime=regime,
                   n_cases=len(g), access=g.access.iloc[0], n_failures=int((g.status != 'ok').sum()),
                   n_zero=int(((g.status == 'ok') & (g.reason == 0)).sum()))
        for name in ['wall_s', 'cpu_s', 'setup_wall_s', 'setup_cpu_s', 'actual_predictor_rows',
                     'logical_cold_row_cap', 'active_slots', 'distinct_masks']:
            row[name] = quantiles(g[name].astype(float).to_numpy())
        report.append(row)
    frame.to_parquet(out / 'timings.parquet', compression='zstd', index=False)
    data = dict(rows=report, warm_setup=warm_init, runs=timing_runs)
    (out / 'timing_summary.json').write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'collect'))
    parser.add_argument('--fits', type=Path)
    parser.add_argument('--cell', choices=MODELS)
    parser.add_argument('--mode', choices=('pilot', 'test'), default='test')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--n', type=int)
    parser.add_argument('--raw', type=Path)
    parser.add_argument('--memory-mb', type=int)
    args = parser.parse_args()
    with threadpool_limits(1):
        if args.action == 'collect':
            collect(args.raw, args.out, pd.read_parquet(args.out / 'cases.parquet'), args.out)
        else:
            if args.mode == 'test' and args.n not in (None, 80):
                raise ValueError('live test n is locked to first 80 cases')
            args.out.mkdir(parents=True, exist_ok=False)
            start = clock()
            data, warm = trial(args.fits, args.mode, args.cell, args.n or 80)
            wall, cpu = elapsed(start)
            data.to_parquet(args.out / 'timings.parquet', compression='zstd', index=False)
            result = dict(mode=args.mode, cell=args.cell, n_episodes=len(data), n_cases=int(data.case_id.nunique()),
                          wall_s=wall, cpu_s=cpu, warm_setup=warm, processor=cpu_model(), threads=1,
                          affinity=sorted(os.sched_getaffinity(0)), memory_allocation_mb=args.memory_mb,
                          command=sys.argv, bytes=(args.out / 'timings.parquet').stat().st_size)
            (args.out / 'complete.json').write_text(json.dumps(result, indent=2) + '\n')
            print(args.cell, len(data), wall, cpu, flush=True)


if __name__ == '__main__':
    main()
