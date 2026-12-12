"""Small independent reranking oracles and explicit optimization-path tests."""
import itertools
import unittest

import numpy as np

from boards import SCALE
from frontier import Context, RULES, endpoints, ordinal_solve


def raw_scores(x):
    # Independent, direct pairwise computation. Includes self as tie then subtracts it.
    return np.array([sum(2 if v > u else 1 if v == u else 0
                         for col in range(x.shape[1]) for v in [x[i, col]] for u in x[:, col]) - x.shape[1]
                     for i in range(x.shape[0])])


def oracle(x, i, hi, touched):
    y = x.copy()
    y[i, touched] = hi[i, touched]
    p = [y.sum(axis=1), np.median(y, axis=1), raw_scores(y)]
    return np.array([v[i] - max(np.delete(v, i)) for v in p])


class Exactness(unittest.TestCase):
    def test_all_small_choices(self):
        rng = np.random.default_rng(49911)
        n_cases = 320
        for t in range(n_cases):
            n, m = rng.integers(2, 9), 1 + (t % 8)
            x = rng.integers(0, 9, size=(n, m))
            hi = np.minimum(x + rng.integers(0, 7, size=(n, m)), 8)
            i = int(rng.integers(n))
            ctx = Context(x)
            pre = ctx.ordinal(hi)
            np.testing.assert_array_equal(ctx.base['borda'], raw_scores(x))
            masks = [np.array(z, dtype=bool) for z in itertools.product((False, True), repeat=m)]
            margin = np.array([oracle(x, i, hi, z) for z in masks])
            card = np.array([z.sum() for z in masks])
            for strict in (False, True):
                a = ctx.attack(i, hi, pre, strict)
                ok = margin > 0 if strict else margin >= 0
                for j, rule in enumerate(RULES):
                    sol = a.solve(rule)
                    best = np.min(card[ok[:, j]]) if np.any(ok[:, j]) else -1
                    self.assertEqual(sol.k, best, (t, rule, strict, x, hi))
                    if best >= 0:
                        witness = oracle(x, i, hi, sol.selected)[j]
                        self.assertTrue(witness > 0 if strict else witness >= 0)
                    p = [ok[card == k, j].mean() for k in range(m + 1)]
                    np.testing.assert_array_equal(p, a.exact_random(rule))
                    orders = np.vstack([rng.permutation(m) for _ in range(7)])
                    inv = np.argsort(orders, axis=1)
                    actual = a.permutation_cost(rule, inv)
                    for row, order in enumerate(orders):
                        path = [oracle(x, i, hi, order[:k])[j] for k in range(m + 1)]
                        expect = next((k for k, v in enumerate(path) if v > 0 or (not strict and v == 0)), m + 1)
                        self.assertEqual(actual[row], expect, (t, rule, strict))

    def test_milp_both_certificates(self):
        def make(a):
            return np.pad(np.array(a), ((0, 0), (0, 11)))
        w = make([[5, 6], [7, 4]])
        a = ordinal_solve(w, np.array([6, 4]), 13)
        self.assertEqual(a.k, 1)
        self.assertEqual(a.method, 'borda_milp_optimal')
        w = make([[5, 7], [7, 5]])
        b = ordinal_solve(w, np.array([6, 6]), 13)
        self.assertEqual(b.k, 2)
        self.assertEqual(b.method, 'borda_milp_infeasible_below')

    def test_endpoints_and_ties(self):
        x = np.array([0, 1, SCALE - 1, SCALE])
        np.testing.assert_array_equal(endpoints(x, 0, 'absolute'), x)
        np.testing.assert_array_equal(endpoints(x, 0, 'headroom'), x)
        np.testing.assert_array_equal(endpoints(x, 100, 'absolute'), np.full(4, SCALE))
        np.testing.assert_array_equal(endpoints(x, 100, 'headroom'), np.full(4, SCALE))
        np.testing.assert_array_equal(endpoints(x, 50, 'headroom'), [SCALE // 2, SCALE // 2, SCALE - 1, SCALE])
        board = Context(np.array([[1, 2, 3], [1, 2, 3]]))
        for r in RULES:
            self.assertEqual(board.attack(0, board.x, board.ordinal(board.x), False).solve(r).k, 0)
            self.assertEqual(board.attack(0, board.x, board.ordinal(board.x), True).solve(r).k, -1)


if __name__ == '__main__':
    unittest.main()
