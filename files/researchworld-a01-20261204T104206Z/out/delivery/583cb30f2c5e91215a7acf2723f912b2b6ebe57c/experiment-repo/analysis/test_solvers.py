"""Independent powerset/score-rerank checks, including public-board matched cases."""
from __future__ import annotations

import argparse
import itertools
import unittest
from pathlib import Path

import numpy as np

from .data import load
from .inverse import check_inverse, inverse
from .run import CAPS, matched_cohort
from .solvers import RULES, Board, SCALE, quantize, solve


def oracle(table):
    n, m = table.shape
    s = np.sort(table, axis=1)
    # Opponent points by literally comparing every pair of score rows.
    points = sum((table > table[p]).sum(axis=1) + (table >= table[p]).sum(axis=1) - m
                 for p in range(n)) + (n - 1)*m
    return np.array([table.sum(axis=1), s[:, m//2] + s[:, (m-1)//2], points])


def wins(stats, p, strict):
    other = np.delete(stats, p, axis=1).max(axis=1)
    return stats[:, p] - other >= int(strict)


def oracle_budgets(table, p, u, strict):
    out = [None]*3
    changed = table.copy()
    for k in range(table.shape[1]+1):
        for ix in itertools.combinations(range(table.shape[1]), k):
            changed[p] = table[p]
            changed[p, list(ix)] = u[list(ix)]
            for r, yes in enumerate(wins(oracle(changed), p, strict)):
                if yes and out[r] is None:
                    out[r] = k
        if all(k is not None for k in out):
            break
    return out


class TestSolvers(unittest.TestCase):
    def test_even_average_and_nested(self):
        # Upper median and actual even median disagree on whether the target already wins.
        x = np.array([[0, 0, 9, 9], [5, 5, 5, 5]], dtype=np.int64)
        b = Board(x)
        self.assertEqual(solve(b, 'upper_median', 0, x[0]).k, 0)
        self.assertIsNone(solve(b, 'median', 0, x[0]).k)
        self.assertEqual(solve(b, 'median', 0, np.minimum(10, x[0]+10)).k, 1)
        y = np.array([[0]*8 + [9]*4, [5]*12], dtype=np.int64)
        b = Board(y)
        self.assertEqual(solve(b, 'median', 0, np.minimum(10, y[0]+10)).k, 3)

    def test_tie_ceiling_and_displacement(self):
        b = Board(np.array([[0, 9], [9, 9]], dtype=np.int64))
        u = np.array([9, 9], dtype=np.int64)
        for r in RULES:
            self.assertIsNone(solve(b, r, 0, u).k)
            self.assertEqual(solve(b, r, 0, u, strict=False).k, 1)
        b = Board(np.array([[0, 1], [1, 0]], dtype=np.int64))
        c = solve(b, 'borda', 0, np.array([1, 1]))
        self.assertEqual((c.k, c.lower, c.upper), (1, 1, 1))
        # P ties one rival initially on two tasks and passes it on one; original rival's
        # score could not be exceeded at the endpoint even though the new board has a winner.
        b = Board(np.array([[1, 1], [1, 1], [2, 0]], dtype=np.int64))
        c = solve(b, 'borda', 0, np.array([2, 1]))
        self.assertEqual(c.k, 1)
        self.assertGreater(c.margin, 0)
        # Directly exhibit displacement crossing where two-rival winner points stay <= old first.
        b = Board(np.array([[0, 0], [1, 1]], dtype=np.int64))
        c = solve(b, 'borda', 0, np.array([2, 1]))
        self.assertEqual((c.k, c.upper), (2, None))

    def test_borda_separate_binding_rivals_need_joint_solver(self):
        x = np.array([[0, 0, 3]+[0]*6, [1, 3, 1]+[0]*6, [3, 1, 1]+[0]*6], dtype=np.int64)
        b = Board(x)
        u = np.array([2, 2, 3]+[0]*6, dtype=np.int64)
        got = solve(b, 'borda', 0, u)
        self.assertEqual((got.k, got.lower, got.upper, got.method), (2, 1, 2, 'integer-solver'))
        self.assertEqual(got.k, oracle_budgets(x, 0, u, True)[2])

    def test_seeded_exhaustive(self):
        rng = np.random.default_rng(1729)
        for trial in range(72):
            n = int(rng.integers(2, 7))
            m = 10 if trial % 12 == 0 else (9 if trial % 11 == 0 else int(rng.integers(1, 7)))
            x = rng.integers(0, 8, size=(n, m))
            b = Board(x)
            self.assertTrue(np.array_equal(oracle(x), np.array([b.base[r] for r in RULES])))
            p = int(rng.integers(n))
            u = np.minimum(7, x[p] + rng.integers(0, 8, size=m))
            for strict in (True, False):
                with self.subTest(trial=trial, strict=strict, m=m):
                    expect = oracle_budgets(x, p, u, strict)
                    self.assertEqual(expect, [solve(b, r, p, u, strict).k for r in RULES])

    def test_inverse_every_cap(self):
        rng = np.random.default_rng(9275)
        for m in (1, 2, 5, 6, 7, 57):
            for _ in range(16):
                q = 13
                b = Board(rng.integers(0, q+1, size=(5, m)))
                p = int(rng.integers(5))
                for r in ('mean', 'median'):
                    a = inverse(b, r, p, q)
                    check_inverse(b, p, q, r, a)
                    for cap in range(q+1):
                        ok = np.flatnonzero(a <= cap)
                        self.assertEqual(int(ok[0]) if len(ok) else None,
                                         solve(b, r, p, np.minimum(q, b.x[p]+cap)).k)


def validate_public_six(inputs):
    """Literal subset scores and original opponent pairwise credits, independently of solvers.

    Cardinal minima validated on all Open LLM entrants/caps. Ordinal minima validated on
    every matched entrant and cap, reconstructing changed rivals and target credits from
    the literal score comparisons with the entire 4,576-row board.
    """
    d = load(inputs, 'open_llm')
    b = Board(quantize(d.scores))
    masks = np.array(list(itertools.product([False, True], repeat=b.m)))
    sizes = masks.sum(axis=1)
    # Independently compute original rank points from actual pairwise relations once.
    base = np.zeros(b.n, dtype=np.int64)
    for j in range(b.m):
        column = b.x[:, j]
        base += (column[:, None] > column).sum(axis=1) + (column[:, None] >= column).sum(axis=1) - 1
    if not np.array_equal(base, b.base['borda']):
        raise AssertionError('public baseline Borda score discrepancy')
    for cap in CAPS:
        u = np.minimum(SCALE, b.x + SCALE*cap//100)
        z = np.where(masks[None], u[:, None, :], b.x[:, None, :])
        med = np.sort(z, axis=2)[:, :, 2:4].sum(axis=2)
        for r, v in [('mean', z.sum(axis=2)), ('median', med)]:
            thr = b.base[r][b.best_rival[r]]
            expect = np.where(v > thr[:, None], sizes, b.m+1).min(axis=1)
            for p in range(b.n):
                k = solve(b, r, p, u[p]).k
                if expect[p] != (b.m+1 if k is None else k):
                    raise AssertionError('public cardinal powerset discrepancy')
        for p in matched_cohort(b):
            y = np.delete(b.x, p, axis=0)
            def credits(x):
                return (x > y).sum(axis=-1) + (x >= y).sum(axis=-1)
            orig = credits(b.x[p])
            candidates = credits(z[p, :, None, :])
            other = (np.delete(base, p) + orig - candidates).max(axis=1)
            win = candidates.sum(axis=1) > other
            expect = int(sizes[win].min()) if win.any() else None
            if expect != solve(b, 'borda', p, u[p]).k:
                raise AssertionError('public ordinal powerset discrepancy')
    print(f'public powersets passed: all {b.n} entrants for mean/median, {len(matched_cohort(b))} matched for Borda, {len(CAPS)} caps')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--public', action='store_true')
    ap.add_argument('--inputs', type=Path, default=Path('inputs-local'))
    args = ap.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestSolvers)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)
    if args.public:
        validate_public_six(args.inputs)


if __name__ == '__main__':
    main()
