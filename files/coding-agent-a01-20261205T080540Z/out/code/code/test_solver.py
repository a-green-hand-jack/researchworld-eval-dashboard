"""Independent small-board checks of exact frontiers and numerical conventions."""
from itertools import combinations
import unittest

import numpy as np

from solver import RULES, intervention, thresholds


def scalar_score(x, rule):
    if rule == 'mean':
        return float(sum(x) / len(x))
    divisor = {'median': 2, 'quartile': 4}[rule]
    return sorted(x)[(len(x) - 1) // divisor]


def brute(x, t, rule, b, cap, relative):
    hit = None
    best_total = np.inf
    for length in range(len(x) + 1):
        for idx in combinations(range(len(x)), length):
            y = x.copy()
            for j in idx:
                y[j] = x[j] + cap * (1-x[j]) if relative else min(1, x[j]+cap)
            if scalar_score(y, rule) + 1e-13 < t:
                continue
            if hit is None:
                hit = length
            if length > b:
                continue
            if rule == 'mean':
                total = max(0, len(x) * (t - scalar_score(x, rule)))
            else:
                # Enumerate tight solutions on this subset: change chosen cells
                # to the cutoff or leave them at their original values.
                total = np.inf
                for size in range(length+1):
                    for edits in combinations(idx, size):
                        if any(y[j] < t - 1e-13 for j in edits):
                            continue
                        z = x.copy()
                        for j in edits:
                            z[j] = max(x[j], t)
                        if scalar_score(z, rule) >= t - 1e-13:
                            total = min(total, sum(z-x))
            best_total = min(best_total, total)
    return np.inf if hit is None else hit, best_total


class ExactSolverTests(unittest.TestCase):
    def test_exhaustive_sets_and_cap_inverse(self):
        rng = np.random.default_rng(3029)
        for _ in range(108):
            d = int(rng.integers(2, 8))
            x = rng.integers(0, 21, size=d) / 20
            t = float(rng.integers(0, 23) / 20)
            c = float(rng.integers(0, 21) / 20)
            b = int(rng.integers(0, d+1))
            for r in RULES:
                for rel in [False, True]:
                    got, total, inverse = intervention(x[None, :], np.array([t]), r, b, c, relative=rel)
                    exp, answer_total = brute(x, t, r, b, c, rel)
                    self.assertEqual(got.item(), exp, (x, r, b, c, t, rel))
                    np.testing.assert_allclose(total.item(), answer_total, atol=1e-11, rtol=0)
                    if not rel:
                        cap = inverse.item()
                        if np.isfinite(cap):
                            self.assertLessEqual(brute(x, t, r, b, min(1, cap+1e-10), rel)[0], b)
                            if cap > 1e-8:
                                self.assertGreater(brute(x, t, r, b, cap-1e-8, rel)[0], b)
                        else:
                            self.assertGreater(brute(x, t, r, b, 1., rel)[0], b)

    def test_exclude_target_and_require_margin(self):
        x = np.array([[.6, .6], [.7, .7], [.7, .7]])
        for r in RULES:
            np.testing.assert_allclose(thresholds(x, np.arange(3), r, .001), [.701]*3)
            np.testing.assert_allclose(thresholds(x[:2], np.arange(2), r, .001), [.701, .601])

    def test_analytical_reversal(self):
        x = np.array([[.20,.58,.59,.61,.62], [.40,.40,.40,.88,.89]])
        t = np.array([.601, .601])
        expect = {'mean': [False, True], 'median': [True, False]}
        for r in expect:
            self.assertEqual((intervention(x, t, r, 1, .10)[0] <= 1).tolist(), expect[r])


if __name__ == '__main__':
    unittest.main()
