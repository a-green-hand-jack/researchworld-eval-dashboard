"""Independent exhaustive counterfactuals with rank-from-scratch and lattice checks."""
import itertools
import unittest
from unittest.mock import patch

import numpy as np
from scipy.stats import rankdata

from .exact import Board, RULES, solve_median
from .frontier import inverse, intervals, label, verify_inverse


def full_aggregates(x):
    return (x.sum(axis=1), 2*np.median(x, axis=1), (2*(rankdata(x, axis=0)-1)).sum(axis=1))


def oracle(x, i, u, co):
    """Rebuild the score table and ranks on every subset; no margin shortcuts."""
    n, m = x.shape
    out = [None]*len(RULES)
    for k in range(m+1):
        for s in itertools.combinations(range(m), k):
            y = x.copy()
            y[i, list(s)] = u[list(s)]
            for j, z in enumerate(full_aggregates(y)):
                if out[j] is None and int(z[i] - np.delete(z, i).max()) >= int(not co):
                    out[j] = k
        if all(z is not None for z in out):
            break
    return out


class Tests(unittest.TestCase):
    def test_exhaustive_with_ties(self):
        rng = np.random.default_rng(160721)
        for m in range(1, 9):
            for rep in range(8):
                n = int(rng.integers(2, 8))
                q = 12
                x = rng.integers(0, q+1, (n, m))
                i = rep % n
                u = np.minimum(q, x[i]+rng.integers(0, q+1, m))
                b = Board(x)
                for co in (False, True):
                    actual = [b.solve(r, i, u, co).k for r in RULES]
                    self.assertEqual(actual, oracle(x, i, u, co))

    def test_borda_from_scratch_random_demotion_and_milp(self):
        rng = np.random.default_rng(3289)
        found_gap = found_binding_conflict = False
        for rep in range(1000):
            n, m, q = 4, 9, 8
            x = rng.integers(0, q+1, (n, m))
            i = rep % n
            u = np.minimum(q, x[i] + rng.integers(0, q//2, m))
            b = Board(x)
            s = b.solve('borda', i, u)
            if s.k is not None and (s.no_displacement is None or s.k < s.no_displacement):
                if not found_gap:
                    self.assertEqual(s.k, oracle(x, i, u, False)[2])
                found_gap = True
            if s.method == 'borda_milp':
                self.assertEqual(s.k, oracle(x, i, u, False)[2])
                found_binding_conflict = True
                # A failed solver must preserve a feasible upper bound but not
                # report unreachability or a certified minimum.
                class Failure:
                    status = 1
                    x = None
                with patch('audit.exact.milp', return_value=Failure()):
                    f = b.solve('borda', i, u)
                    self.assertEqual(f.status, 'unresolved')
                    self.assertLessEqual(f.lower, s.k)
                    self.assertGreaterEqual(f.upper, s.k)
            if found_gap and found_binding_conflict:
                break
        self.assertTrue(found_gap)
        self.assertTrue(found_binding_conflict)

    def test_even_thresholds_against_exhaustion(self):
        rng = np.random.default_rng(9211)
        # Nine plus tasks triggers the nested-threshold routine rather than
        # enumeration; t can be odd since it is a sum of two middle scores.
        for rep in range(100):
            x = rng.integers(0, 13, 10)
            u = np.minimum(12, x + rng.integers(0, 13, 10))
            t = int(rng.integers(0, 25))
            masks = (np.arange(2**len(x))[:, None] >> np.arange(len(x))) & 1
            vals = 2*np.median(np.where(masks, u, x), axis=1)
            for co in (False, True):
                expected = masks.sum(axis=1)[vals >= t + int(not co)]
                s = solve_median(x, u, t, co)
                self.assertEqual(s.k, int(expected.min()) if len(expected) else None)
                if s.k is not None:
                    y = x.copy()
                    y[s.support] = u[s.support]
                    self.assertGreaterEqual(2*np.median(y), t + int(not co))

    def test_grid_independent_inverse_and_cap_monotonicity(self):
        rng = np.random.default_rng(52010)
        for m in (1, 3, 6, 7):
            for _ in range(12):
                q = 8
                x = rng.integers(0, q+1, (4, m))
                b = Board(x)
                a, c = inverse(b, 0, q)
                verify_inverse(b, 0, q, a, c)
                order = intervals(a, c, q)
                t = np.full((2, m+1), q+1)
                prev = [m+1]*3
                for cap in range(q+1):
                    wins = oracle(x, 0, np.minimum(q, x[0]+cap), False)
                    ks = [z if z is not None else m+1 for z in wins]
                    self.assertTrue(all(kk <= pp for kk, pp in zip(ks, prev)))
                    prev = ks
                    for j in (0, 1):
                        t[j, ks[j]:] = np.minimum(t[j, ks[j]:], cap)
                    row, = [(k, u, v) for lo, hi, k, u, v in order if lo <= cap <= hi]
                    self.assertEqual(row, (label(*ks[:2], m+1), *wins[:2]))
                self.assertTrue(np.array_equal(t, np.stack([a, c])))

    def test_ceiling_and_ties(self):
        b = Board([[0, 3, 3], [3, 3, 3], [3, 3, 3]])
        for r in RULES:
            s = b.solve(r, 0, np.full(3, 3))
            self.assertEqual(s.status, 'unreachable')
            self.assertEqual(s.replay_margin, 0)
        self.assertEqual(b.solve('mean', 0, np.full(3, 3), co=True).k, 1)
        self.assertEqual(b.solve('median', 0, np.full(3, 3), co=True).k, 0)
        self.assertEqual(b.solve('borda', 0, np.full(3, 3), co=True).k, 1)


if __name__ == '__main__':
    unittest.main()