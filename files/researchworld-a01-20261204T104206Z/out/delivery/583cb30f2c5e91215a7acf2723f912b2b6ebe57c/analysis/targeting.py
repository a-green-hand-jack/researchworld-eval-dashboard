"""Compare optimal, uniform-random and two deterministic support choices at matched budgets."""
from __future__ import annotations

import argparse
from math import comb, log, sqrt
from pathlib import Path

import numpy as np

from .data import load
from .run import BOARDS, MAIN_CAPS, jsonl, matched_cohort, read_jsonl, write_csv, write_json
from .sensitivity import HEADROOM, round_ratio
from .solvers import RULES, SCALE, Board, borda_system, quantize, replay_margin, solve, supports, twice_median

SEED = 170211
DRAWS = 8192
Z95 = 1.959963984540054


def wilson(wins, draws):
    p = np.asarray(wins) / draws
    den = 1 + Z95**2 / draws
    half = Z95 * np.sqrt((p*(1-p) + Z95**2/(4*draws)) / draws)
    return np.clip((p + Z95**2/(2*draws) - half) / den, 0, 1), np.clip((p + Z95**2/(2*draws) + half) / den, 0, 1)


def hypergeom(m, movers, need):
    # Exact integer favorable/total subsets, with a float probability for presentation.
    totals = [comb(m, k) for k in range(m+1)]
    wins = [sum(comb(movers, j) * comb(m-movers, k-j)
                for j in range(max(0, need, k-(m-movers)), min(k, movers)+1)) for k in range(m+1)]
    return wins, totals


class Game:
    def __init__(self, board, rule, p, u):
        self.board, self.rule, self.p, self.u = board, rule, p, u
        self.x = board.x[p]
        self.k = solve(board, rule, p, u).k
        self.need = board.threshold(rule, p) - board.base[rule][p]
        if rule == 'mean':
            self.a = u - self.x
        if rule == 'median' and board.m % 2:
            t = board.threshold(rule, p, False) // 2
            self.a = ((self.x <= t) & (u > t)).astype(np.int64)
            self.need = (board.m+1)//2 - np.count_nonzero(self.x > t)
        if rule == 'borda':
            self.a, self.need, _, _ = borda_system(board, p, u, True)

    def uniform(self, permutations):
        m = self.board.m
        if self.k is None or self.k == 0:
            total = [comb(m, k) for k in range(m+1)]
            return 'constant', total if self.k == 0 else [0]*(m+1), total, None
        if m <= 8:
            s, size = supports(m)
            wins = np.bincount(size, weights=self.masks(s), minlength=m+1).astype(int).tolist()
            return 'powerset', wins, np.bincount(size, minlength=m+1).tolist(), None
        if self.rule == 'median':
            n, d = hypergeom(m, int(self.a.sum()), self.need)
            return 'hypergeometric', n, d, None
        if self.rule == 'mean' and np.all(self.a == self.a[0]):
            d = [comb(m, k) for k in range(m+1)]
            return 'equal-increments', [v if k >= self.k else 0 for k, v in enumerate(d)], d, None
        first = self.prefixes(permutations)
        n = np.bincount(first, minlength=m+2).cumsum()[:m+1].tolist()
        return 'monte_carlo', n, [len(first)]*(m+1), first

    def masks(self, masks):
        if self.rule == 'mean':
            return masks @ self.a >= self.need
        if self.rule == 'median':
            return twice_median(np.where(masks, self.u, self.x)) >= self.board.threshold(self.rule, self.p)
        return np.all(masks @ self.a.T >= self.need, axis=1)

    def prefixes(self, permutations):
        m = self.board.m
        if self.k == 0 or self.k is None:
            return np.full(len(permutations), 0 if self.k == 0 else m+1, dtype=np.int64)
        if self.rule == 'mean' or (self.rule == 'median' and m % 2):
            return 1 + np.count_nonzero(self.a[permutations].cumsum(axis=1) < self.need, axis=1)
        if self.rule == 'borda':
            k = np.zeros(len(permutations), dtype=np.int64)
            for a, req in zip(self.a, self.need):
                k = np.maximum(k, 1 + np.count_nonzero(a[permutations].cumsum(axis=1) < req, axis=1))
            return k
        masks = np.argsort(permutations, axis=1)[:, None, :] < np.arange(m+1)[None, :, None]
        return np.count_nonzero(~self.masks(masks), axis=1)

    def heuristics(self):
        m = self.board.m
        low = np.argsort(self.x, kind='stable')
        # Rank by the one-step improvement in the target's worst-rival margin,
        # including any rival demotion. Baseline margin is constant across tasks.
        one = np.argsort([-replay_margin(self.board, self.rule, self.p, self.u, np.array([j]))
                          for j in range(m)], kind='stable')
        ks = self.prefixes(np.array([low, one]))
        for k, order in zip(ks, [low, one]):
            if k <= m and replay_margin(self.board, self.rule, self.p, self.u, order[:k]) < 1:
                raise AssertionError('heuristic witness failed')
            if k > 0 and replay_margin(self.board, self.rule, self.p, self.u, order[:min(m, k-1)]) >= 1:
                raise AssertionError('heuristic not minimal for its fixed order')
        return [int(k) if k <= m else None for k in ks], low, one


class Aggregate:
    def __init__(self, m):
        self.m = m
        self.n = self.n_opt = 0
        self.successes = np.zeros((3, m+1), dtype=np.int64)  # oracle, lowest, one-step
        self.successes_opt = np.zeros(2, dtype=np.int64)
        self.exact = np.zeros(m+1, dtype=float)
        self.exact_opt = 0.
        self.mc_n = 0
        self.mc = np.zeros((DRAWS, m+1), dtype=np.int64)
        self.mc_opt = np.zeros(DRAWS, dtype=np.int64)

    def add(self, a, h, p, first):
        self.n += 1
        budgets = np.arange(self.m+1)
        for j, k in enumerate([a, *h]):
            if k is not None:
                self.successes[j] += budgets >= k
        if a is not None:
            self.n_opt += 1
            self.successes_opt += np.array([k is not None and k <= a for k in h])
        if first is None:
            self.exact += p
            if a is not None:
                self.exact_opt += p[a]
        else:
            self.mc_n += 1
            self.mc += first[:, None] <= budgets
            self.mc_opt += first <= a

    def rand(self, exact, sim, n):
        if not n:
            return dict(random_p=None, mc_se=None, random_ci_low=None, random_ci_high=None)
        # Hoeffding on independent random permutations for the mean over fixed entrants.
        # Exploit shared draws: variation in a draw-level mean includes within-draw covariance.
        p = (exact + sim.mean()) / n
        se = sim.std(ddof=1) / (n * sqrt(DRAWS))
        hw = (self.mc_n / n) * sqrt(log(40)/(2*DRAWS))
        return dict(random_p=float(p), mc_se=float(se), random_ci_low=float(max(0., p-hw)), random_ci_high=float(min(1., p+hw)))

    def at_optimal(self, ctx):
        return {**ctx, 'n': self.n_opt, 'of_matched': self.n, 'mc_cases': self.mc_n,
                'draws_when_mc': DRAWS, 'lowest_successes': int(self.successes_opt[0]),
                'one_step_successes': int(self.successes_opt[1]), **self.rand(self.exact_opt, self.mc_opt, self.n_opt)}

    def at_budgets(self, ctx):
        for k in range(self.m+1):
            a, l, o = self.successes[:, k]
            yield {**ctx, 'k': k, 'n': self.n, 'mc_cases': self.mc_n, 'draws_when_mc': DRAWS,
                   'optimal_successes': int(a), 'lowest_successes': int(l), 'one_step_successes': int(o),
                   **self.rand(self.exact[k], self.mc[:, k], self.n)}


def run(inputs, b, out):
    d = load(inputs, b)
    board = Board(quantize(d.scores))
    m = board.m
    pset = matched_cohort(board)
    # Common draws across targets, caps, and rules within a board; independently seeded boards.
    seed = SEED + BOARDS.index(b)
    rng = np.random.default_rng(seed)
    perm = rng.permuted(np.broadcast_to(np.arange(m), (DRAWS, m)), axis=1)
    base = {(r['id'], r['rule'], r['cap']): r['k'] for r in read_jsonl(out / 'primary.jsonl.gz') if r['cap'] in MAIN_CAPS}
    at_opt, at_budgets = [], []
    with jsonl(out / 'targeting.jsonl.gz') as emit:
        for scenario, caps in [('additive_points', MAIN_CAPS), ('headroom_percent', HEADROOM)]:
            for cap in caps:
                u = (np.minimum(SCALE, board.x + SCALE*cap//100) if scenario == 'additive_points' else
                     board.x + round_ratio((SCALE-board.x)*cap, 100))
                for r in RULES:
                    ctx = dict(board=b, scenario=scenario, cap=cap, rule=r, m=m)
                    agg = Aggregate(m)
                    for p in pset:
                        g = Game(board, r, p, u[p])
                        mode, n, draws, first = g.uniform(perm)
                        h, low, one = g.heuristics()
                        if scenario == 'additive_points' and g.k != base[d.ids[p], r, cap]:
                            raise AssertionError('targeting optimum disagrees with primary case')
                        if np.any(np.diff(np.asarray(n)/draws) < 0) or (g.k is not None) != (n[-1] == draws[-1]):
                            raise AssertionError('targeting endpoint or budget monotonicity failed')
                        if g.k is not None and (any(k is None or k < g.k for k in h) or any(n[:g.k])):
                            raise AssertionError('a targeting control contradicted the certified optimum')
                        lo, hi = map(np.ndarray.tolist, wilson(n, DRAWS)) if first is not None else (None, None)
                        emit({**ctx, 'id': d.ids[p], 'optimal_k': g.k, 'uniform_method': mode,
                              'uniform_successes': n, 'uniform_total': draws,
                              'mc_wilson95_lo': lo, 'mc_wilson95_hi': hi,
                              'lowest_k': h[0], 'one_step_k': h[1],
                              'lowest_order': low.tolist(), 'one_step_order': one.tolist(),
                              'mean_equal_increments': bool(np.all(u[p]-board.x[p] == u[p, 0]-board.x[p, 0])),
                              'saturated_under_additive_cap': int(np.count_nonzero(u[p]-board.x[p] < SCALE*cap//100))
                              if scenario == 'additive_points' else None})
                        agg.add(g.k, h, np.asarray(n) / draws, first)
                    at_opt.append(agg.at_optimal(ctx))
                    at_budgets.extend(agg.at_budgets(ctx))
    write_csv(out / 'targeting_at_optimal.csv', at_opt)
    write_csv(out / 'targeting_by_budget.csv', at_budgets)
    write_json(out / 'targeting_audit.json', {'board': b, 'seed': seed, 'draws': DRAWS, 'rng': 'NumPy default_rng(PCG64)',
                                             'cohort': len(pset), 'scenarios': ['additive_points', 'headroom_percent'],
                                             'cases': len(pset)*len(RULES)*(len(MAIN_CAPS)+len(HEADROOM))})
    print(f'{b}: targeting comparisons on {len(pset)} matched entrants, exact or {DRAWS} draws', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', default=Path('inputs-local'), type=Path)
    ap.add_argument('--out', default=Path('analysis/results'), type=Path)
    ap.add_argument('--board', choices=(*BOARDS, 'both'), default='both')
    args = ap.parse_args()
    for b in BOARDS if args.board == 'both' else (args.board,):
        run(args.inputs, b, args.out / b)


if __name__ == '__main__':
    main()
