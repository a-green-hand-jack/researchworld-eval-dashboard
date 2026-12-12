"""Run the frozen design; outputs contain every case, with integer cost/witness."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from boards import Board, SCALE, load
from frontier import Context, RULES, endpoints

CAPS = (1, 2, 5, 10, 15, 20, 30, 40, 60, 100)
LOO_CAPS = (5, 10, 20, 40)
SEED = 47011
PERMUTATIONS = 2048


def design(name: str):
    for mode, tie in [('absolute', 'cofirst'), ('absolute', 'strict'), ('headroom', 'cofirst')]:
        for cap in CAPS:
            yield 'published', mode, tie, cap, -1
    if name == 'oll':
        for variant in ('raw', 'dedup', 'available'):
            for cap in CAPS:
                yield variant, 'absolute', 'cofirst', cap, -1
    for j in range(57 if name == 'helm' else 6):
        for cap in LOO_CAPS:
            yield 'published', 'absolute', 'cofirst', cap, j


def metadata(board: Board, ctx: Context) -> dict:
    return dict(board=board.name, variant=board.variant, tasks=board.tasks, n=ctx.n, m=ctx.m,
                **board.metadata, leaders={r: board.ids[ctx.ranks[r] == 1].tolist() for r in RULES})


def make_rows(board: Board, ctx: Context, mode: str, tie: str, cap: int, omitted: str,
              full_common: np.ndarray, full_rank: np.ndarray, inv: np.ndarray,
              cases: list, rand: list, mc: list) -> None:
    hi = endpoints(ctx.x, cap, mode)
    ordinal = ctx.ordinal(hi)
    do_random = board.variant == 'published' and mode == 'absolute' and tie == 'cofirst' and not omitted
    full = np.ones((1, ctx.m), dtype=bool)
    cohorts = {'all': full_common, 'top_quarter': full_common & (full_rank <= int(np.ceil(ctx.n / 4)))}
    inc = {c: np.zeros((len(RULES), ctx.m + 1, len(inv)), dtype=np.int32) for c in cohorts} if do_random and ctx.m > 12 else {}
    key = (board.name, board.variant, mode, tie, cap, omitted, ctx.n, ctx.m)
    for i, entry in enumerate(board.ids):
        a = ctx.attack(i, hi, ordinal, tie == 'strict')
        for r, rule in enumerate(RULES):
            sol = a.solve(rule)
            fixed = a.fixed_borda() if rule == 'borda' else None
            if fixed is not None and fixed.k >= 0 and (sol.k < 0 or sol.k > fixed.k):
                raise AssertionError('Recomputed Borda weaker than frozen-incumbent ablation')
            if sol.k < 0 and a.win(rule, full)[0]:
                raise AssertionError('Infeasible cost despite winning under full saturation')
            if sol.k >= 0 and np.any(a.gain[sol.selected] <= 0):
                raise AssertionError('Witness contains a non-improving task')
            total_gain = 0 if sol.k < 0 else int(a.gain[sol.selected].sum())
            if rule == 'borda':
                selected = sol.selected if sol.k >= 0 else np.arange(ctx.m)
                # First screened row with highest post-attack rival score among ties.
                d_at_z = (a.w - ordinal[0][i])[:, selected].sum(axis=1)
                rival = int(a.rivals[(ctx.base[rule][a.rivals] - d_at_z).argmax()])
                original = int(ctx.leaders[rule][0 if ctx.leaders[rule][0] != i else 1])
                leader_switched = int((ctx.base[rule][rival] - d_at_z[a.rivals == rival][0]) >
                                      (ctx.base[rule][original] - d_at_z[a.rivals == original][0]))
            else:
                leader_switched = 0
            cases.append((*key, entry, rule, int(full_rank[i]), int(ctx.ranks[rule][i]), bool(full_common[i]),
                          sol.k, sol.mask, total_gain, sol.method, fixed.k if fixed else -2, leader_switched))
            if not do_random:
                continue
            if ctx.m <= 12:
                prob = a.exact_random(rule)
                n_perm = 0
            else:
                pc = a.permutation_cost(rule, inv)
                prob = np.bincount(pc, minlength=ctx.m + 2).cumsum()[:ctx.m + 1] / len(inv)
                n_perm = len(inv)
                outcome = pc[None, :] <= np.arange(ctx.m + 1)[:, None]
                for c, keep in cohorts.items():
                    if keep[i]:
                        inc[c][r] += outcome
            if sol.k >= 0:
                assert not np.any(prob[:sol.k]) and prob[-1] == 1
            else:
                assert not np.any(prob)
            rand.append((board.name, cap, entry, rule, ctx.m, n_perm, prob.tolist()))
    for c, counts in inc.items():
        denominator = int(cohorts[c].sum())
        for rule, r_counts in zip(RULES, counts, strict=True):
            p = r_counts / denominator
            mean, se = p.mean(axis=1), p.std(axis=1, ddof=1) / np.sqrt(len(inv))
            # Two-sided pointwise empirical Bernstein interval (Maurer & Pontil 2009, Thm 4 + union bound).
            log_term = np.log(4 / 0.05)
            radius = np.sqrt(2 * log_term) * se + 7 * log_term / (3 * (len(inv) - 1))
            for k in range(ctx.m + 1):
                mc.append((board.name, cap, rule, c, k, len(inv), denominator, mean[k], se[k],
                           max(0.0, mean[k] - radius[k]), min(1.0, mean[k] + radius[k])))


CASE_COLS = ['board', 'variant', 'cap_mode', 'tie', 'cap', 'omitted_task', 'n', 'm',
             'entry', 'rule', 'reference_rank', 'baseline_rank', 'common_challenger',
             'k', 'witness_mask', 'witness_gain_ticks', 'solver', 'k_fixed_borda', 'rival_leader_switch']
RANDOM_COLS = ['board', 'cap', 'entry', 'rule', 'm', 'n_permutations', 'p_success']
MC_COLS = ['board', 'cap', 'rule', 'cohort', 'k', 'n_permutations', 'n_entries', 'p_success',
           'mc_se', 'mc_low_95', 'mc_high_95']


def run(name: str, data: Path, out: Path) -> None:
    start = perf_counter()
    out.mkdir(parents=True, exist_ok=True)
    boards = {v: load(data, name, v) for v in (('published',) if name == 'helm' else
                                              ('published', 'raw', 'dedup', 'available'))}
    full = {v: Context(b.scores) for v, b in boards.items()}
    # Cohort reference is local to each variant, but remains fixed across caps/rules/task omissions.
    full_common = {v: np.logical_and.reduce([c.ranks[r] > 1 for r in RULES]) for v, c in full.items()}
    inv = np.argsort(np.argsort(np.random.default_rng(SEED).random((PERMUTATIONS, full['published'].m)), axis=1), axis=1)
    cases, rand, mc = [], [], []
    key = None
    for v, mode, tie, cap, j in design(name):
        if key != (v, j):
            board = boards[v] if j == -1 else boards[v].omit(j)
            ctx = full[v] if j == -1 else Context(board.scores)
            key = v, j
        omitted = '' if j == -1 else boards[v].tasks[j]
        make_rows(board, ctx, mode, tie, cap, omitted, full_common[v], full[v].ranks['mean'], inv, cases, rand, mc)
        if not omitted or (j % 5 == 0 and cap == LOO_CAPS[-1]):
            print((name, v, mode, tie, cap, omitted, int(perf_counter() - start)), flush=True)
    pd.DataFrame.from_records(cases, columns=CASE_COLS).to_parquet(out / f'{name}_cases.parquet', index=False)
    pd.DataFrame.from_records(rand, columns=RANDOM_COLS).to_parquet(out / f'{name}_random.parquet', index=False)
    pd.DataFrame.from_records(mc, columns=MC_COLS).to_parquet(out / f'{name}_mc.parquet', index=False)
    info = {v: metadata(b, full[v]) for v, b in boards.items()}
    info['design'] = dict(caps=CAPS, loo_caps=LOO_CAPS, ticks=SCALE, seed=SEED, permutations=PERMUTATIONS)
    (out / f'{name}_metadata.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n')
    print(f'{name}: {len(cases)} cases, {len(rand)} random cases, {perf_counter() - start:.2f} s', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', choices=('helm', 'oll'), required=True)
    parser.add_argument('--data', type=Path, default=Path('data'))
    parser.add_argument('--out', type=Path, default=Path('results'))
    args = parser.parse_args()
    run(args.board, args.data, args.out)
