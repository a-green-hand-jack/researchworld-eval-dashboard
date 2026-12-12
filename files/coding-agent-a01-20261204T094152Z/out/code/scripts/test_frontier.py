"""Independent exhaustive checks on small grids; synthetic cases are not evidence."""
import itertools
import unittest
import numpy as np

from frontier import (EPS, RULES, critical_cap, frontier, headroom, midpoint_margins,
                      rival, score, uniform_cost, weighted_cost)


class FrontierTests(unittest.TestCase):
    def test_rival(self):
        np.testing.assert_array_equal(rival(np.array([4., 2., 2.])), [2, 4, 4])
        np.testing.assert_array_equal(rival(np.array([4., 2., 4.])), [4, 4, 4])

    def test_against_exhaustive(self):
        rng = np.random.default_rng(713)
        for i in range(250):
            m = 3 + i % 3
            row = rng.integers(92, 101, size=m)
            caps = rng.integers(0, 4, size=m)
            h = np.minimum(caps, 100-row)[None, :]
            ds = np.array(list(itertools.product(*(range(a+1) for a in h[0]))))
            y = row + ds
            for r in RULES + ('upper',):
                t = rng.integers(94*m, 102*m+1) / m if r == 'mean' else rng.integers(94, 102)
                won = score(y, r) >= t-EPS
                poss = ds[won]
                f = frontier(row[None, :], r, [t], h)
                for k in range(m+1):
                    valid = poss[np.count_nonzero(poss, axis=1) <= k]
                    self.assertEqual(bool(f.feasible(k)[0]), len(valid) > 0)
                    if len(valid):
                        self.assertAlmostEqual(f.points[0], np.min(np.sum(valid, axis=1)))
                w = rng.integers(1, 5, size=m)
                cost = weighted_cost(row[None, :], r, [t], h, w)
                best = (poss @ w).min() if len(poss) else np.inf
                self.assertAlmostEqual(float(cost[0]), best)
                uniform = uniform_cost(row[None, :], r, [t], h)
                self.assertEqual(np.isfinite(uniform[0]), bool(len(poss)))
                self.assertGreaterEqual(uniform[0]+EPS, f.points[0])

    def test_cap_inverse(self):
        rng = np.random.default_rng(527)
        x = rng.uniform(0, 100, (100, 11))
        for r in RULES:
            t = score(x, r) + rng.uniform(0.1, 10, size=len(x))
            for k in range(x.shape[1]+1):
                needed = critical_cap(x, r, t, k)
                ok = frontier(x, r, t, headroom(x)).feasible(k)
                np.testing.assert_array_equal(np.isfinite(needed), ok)
                plus = np.where(ok, needed+1e-6, 100.)
                minus = np.where(ok, np.maximum(0., needed-1e-6), 100.)
                np.testing.assert_array_equal(frontier(x, r, t, headroom(x, plus[:, None])).feasible(k), ok)
                self.assertFalse(frontier(x, r, t, headroom(x, minus[:, None])).feasible(k).any())

    def test_midpoint(self):
        rng = np.random.default_rng(189)
        for _ in range(60):
            x = rng.integers(90, 101, size=6)[None, :]
            h = np.minimum(100-x, rng.integers(0, 4, size=6))
            ds = np.array(list(itertools.product(*(np.arange(2*a+1)/2 for a in h[0]))))
            y = x + ds
            t = rng.integers(184, 202)/2
            won = ds[np.median(y, axis=1) >= t-EPS]
            f = midpoint_margins(x, [t], h)
            self.assertAlmostEqual(f.points[0], won.sum(1).min() if len(won) else np.inf)
            self.assertAlmostEqual(f.k[0], np.count_nonzero(won, axis=1).min() if len(won) else np.inf)


if __name__ == '__main__':
    unittest.main()
