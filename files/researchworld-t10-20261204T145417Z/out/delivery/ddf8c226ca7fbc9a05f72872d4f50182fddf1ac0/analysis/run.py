"""Run prespecified cells; save every paired audit, interval and diagnostic."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import time

import numpy as np

from betting import betting_batch, wald
from counts import bonferroni, clean_cutoffs, disagreement, hg_invert, hg_table, solve_batch
from design import ALPHA, N_PUBLIC, N_SYNTHETIC, PUBLIC, SEED, SYNTHETIC, audited_rows, cohort


METHODS = ('priority', 'half_priority', 'equal_tail', 'centered', 'disagreement',
           'gold_only', 'bonferroni', 'ppi_raw', 'ppi_hard',
           'wald_raw', 'wald_raw_tuned', 'wald_hard', 'wald_hard_tuned')


def compute_intervals(y, score, hard, M, M0, raw_sum):
    """Audit-only labels y: [replicates, n]. The rest are frozen prediction information."""
    R, n = y.shape
    M1 = M-M0
    m0 = np.sum(1-hard, axis=1, dtype=np.int64)
    x0 = np.sum(y*(1-hard), axis=1, dtype=np.int64)
    x1 = np.sum(y*hard, axis=1, dtype=np.int64)
    m1 = n-m0
    keys = np.column_stack((m0, x0, x1))
    unique, idx = np.unique(keys, return_inverse=True, axis=0)
    idx = idx.reshape(-1)
    result = np.empty((len(unique), 7, 2), dtype=np.int64)
    fallback = np.zeros((len(unique), 7), dtype=np.bool_)
    boundaries = np.r_[0, np.flatnonzero(np.diff(unique[:, 0]))+1, len(unique)]
    for a, b in zip(boundaries[:-1], boundaries[1:]):
        g = int(unique[a, 0])
        h = n-g
        result[a:b, :4], fallback[a:b, :4] = solve_batch(
            hg_table(M0, g), hg_table(M1, h), unique[a:b, 1:],
            clean_cutoffs(M0, M1, g, h), ALPHA)
    for i, (a, b, c) in enumerate(unique.tolist()):
        result[i, 4] = disagreement(M0, M1, a, n-a, b, c)
        result[i, 5] = hg_invert(M, n, b+c, 40)
        result[i, 6] = bonferroni(M0, M1, a, n-a, b, c)
    bounds = np.empty((R, len(METHODS), 2), dtype=np.float64)
    failures = np.zeros((R, len(METHODS)), dtype=bool)
    beta = np.empty((R, 4), dtype=np.float64)
    bounds[:, :7] = result[idx]/M
    failures[:, :7] = fallback[idx]
    for i, (f, fsum) in enumerate(((score, raw_sum), (hard.astype(float), float(M1)))):
        ends, failures[:, 7+i] = betting_batch(M, fsum, y, f, ALPHA)
        bounds[:, 7+i] = ends/M
        for j in range(2):
            bounds[:, 9+2*i+j], beta[:, 2*i+j] = wald(M, fsum/M, y, f, ALPHA, bool(j))
    observed = (x0+x1)[:, None]
    if not np.all((bounds[:, :, 0] >= observed/M-1e-14) &
                  (bounds[:, :, 1] <= (observed+M-n)/M+1e-14) &
                  (bounds[:, :, 0] <= bounds[:, :, 1])):
        raise AssertionError('invalid or logically unsupported interval')
    return dict(m0=m0, x0=x0, m1=m1, x1=x1, bounds=bounds, fallback=failures,
                beta_wald=beta, clean=(x0 == 0) & (x1 == m1), unique_count_states=len(unique))


def run_cell(args):
    name, n, reps, phase, data, out = args
    st, ct = time.perf_counter(), time.process_time()
    code, y, score = cohort(name, data)
    M = len(score)
    hard = (score >= 0.5).astype(np.int64)
    M0 = int((hard == 0).sum())
    rows = audited_rows(M, n, reps, code, phase)
    evals = compute_intervals(y[rows], score[rows], hard[rows], M, M0, float(score.sum()))
    # Only now read unaudited gold for evaluating/enumerating the fixed cohort.
    total = int(y.sum())
    theta = total/M
    fn, fp = int(y[hard == 0].sum()), int((1-y[hard == 1]).sum())
    bounds = evals['bounds']
    covered = (bounds[:, :, 0] <= theta+4e-15) & (bounds[:, :, 1] >= theta-4e-15)
    stem = f'{name}-n{n}'
    output = out / f'{stem}.npz'
    partial = out / f'{stem}.partial.npz'
    np.savez_compressed(partial, audit_ids=rows, methods=np.array(METHODS), covered=covered,
                        total=total, M=M, M0=M0, n=n, alpha=ALPHA, phase=phase,
                        seed_key=np.array([SEED, code, n, phase]), **evals)
    partial.replace(output)
    meta = dict(cohort=name, cohort_id=code, n=n, reps=reps, phase=phase, seed=SEED,
                M=M, M0=M0, M1=M-M0, truth_count=total, truth=theta, FN=fn, FP=fp,
                score_mean=float(score.mean()), score_distinct=int(len(np.unique(score))),
                unique_count_states=evals['unique_count_states'], alpha=ALPHA,
                wall_seconds=time.perf_counter()-st, cpu_seconds=time.process_time()-ct)
    (out / f'{stem}.json').write_text(json.dumps(meta, indent=2) + '\n')
    print(f'{name} n={n} {reps} audits, {meta["unique_count_states"]} count states, '
          f'{meta["wall_seconds"]:.3f}s wall, {meta["cpu_seconds"]:.3f}s CPU', flush=True)
    return meta


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=Path('data'))
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--cohort', nargs='+', choices=list(PUBLIC)+list(SYNTHETIC), required=True)
    p.add_argument('--budgets', nargs='+', type=int, help='subset of prespecified audit sizes')
    p.add_argument('--workers', type=int, default=1)
    p.add_argument('--pilot', type=int, metavar='REPS', help='use separate seed and specified repetitions')
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    todo = []
    for name in args.cohort:
        valid = N_PUBLIC if name in PUBLIC else N_SYNTHETIC
        budgets = valid if args.budgets is None else args.budgets
        if any(n not in valid for n in budgets):
            p.error(f'audit sizes for {name} must be from {valid}')
        reps = args.pilot if args.pilot else (8000 if name in PUBLIC else 4000)
        for n in budgets:
            todo.append((name, n, reps, 0 if args.pilot else 1, args.data, args.out))
    if args.workers == 1:
        for task in todo:
            run_cell(task)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for _ in pool.map(run_cell, todo):
                pass


if __name__ == '__main__':
    main()
