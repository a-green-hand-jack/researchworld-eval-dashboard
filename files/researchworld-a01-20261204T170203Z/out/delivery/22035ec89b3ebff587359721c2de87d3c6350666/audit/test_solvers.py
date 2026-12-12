"""Independent small-problem solver oracles and deterministic regression tests."""
from itertools import permutations, combinations
import unittest

import numpy as np
from scipy.optimize import linprog, minimize

from .solve import RULES, caps, score, solve, rivals, minimum_cap, minimum_tasks
from .panels import pair_counts


def independent_score(y, rule):
    if rule == 'mean':
        return sum(y)/len(y)
    if rule == 'median':
        return float(np.median(y))
    if rule == 'tail':
        return sum(v * max(0., min(len(y)/4-j, 1.)) for j, v in enumerate(sorted(y)))/(len(y)/4)
    if rule == 'geo':
        return np.prod(1+y)**(1/len(y))-1
    raise ValueError(rule)


def active_orders_lp(x, u, t, rule):
    """Enumerate *all* output score orderings, no same-order assumption."""
    n = len(x)
    w = np.zeros(n)
    if rule == 'mean':
        w[:] = 1/n
    if rule == 'median':
        w[(n-1)//2] += .5
        w[n//2] += .5
    if rule == 'tail':
        w = np.clip(n/4 - np.arange(n), 0, 1) / (n/4)
    pc = permutations(range(n)) if rule == 'median' else [tuple(range(n))]
    if rule == 'tail':
        # Global rule is min of the linear weighted sums over all orders.
        mat = [-w[np.argsort(p)] for p in permutations(range(n))]
        rhs = [-t] * len(mat)
    else:
        mat = rhs = None
    out = []
    for p in pc:
        if rule != 'tail':
            mat = [-w[np.argsort(p)]]
            if rule == 'median':
                for i, j in zip(p[:-1], p[1:]):
                    mat.append(np.eye(n)[i] - np.eye(n)[j])
            rhs = [-t] + [0]*(len(mat)-1)
        sol = linprog(np.ones(n)/n, A_ub=mat, b_ub=rhs, bounds=list(zip(x, u)), method='highs')
        if sol.success:
            out.append(sol.fun - np.mean(x))
        else:
            if sol.status != 2:
                raise AssertionError(sol.message)
    return min(out, default=np.inf)


def smooth_reference(x, u, t):
    """Generic constrained optimizer; concave log makes the feasible set convex."""
    if independent_score(u, 'geo') < t - 1e-9:
        return np.inf
    n = len(x)
    s = minimize(lambda y: (y-x).mean(), x0=u, jac=lambda y: np.ones(n)/n,
                 method='SLSQP', bounds=list(zip(x, u)),
                 constraints=[dict(type='ineq', fun=lambda y: np.log1p(y).mean() - np.log1p(t),
                                   jac=lambda y: 1/(n*(1+y)))],
                 options=dict(ftol=1e-12, maxiter=1000))
    if not (s.success and independent_score(s.x, 'geo') >= t-1e-7):
        raise AssertionError(s.message)
    return s.fun


def support_reference(x, u, t, rule):
    for k in range(len(x)+1):
        for ii in combinations(range(len(x)), k):
            y = x.copy()
            y[list(ii)] = u[list(ii)]
            if independent_score(y, rule) >= t-1e-9:
                return k
    return np.inf


class Solvers(unittest.TestCase):
    def test_panel_discordance(self):
        displayed = np.array([1.,0.,2.,1.])
        raw = np.array([0.,1.,2.,2.])
        expected = dict(pairs=6,strict_both=4,discordant=1,tied_display=1,tied_raw=1)
        for chunk in (1,2,3,4,5):
            self.assertEqual(pair_counts(displayed,raw,batch=chunk),expected)

    def test_reference(self):
        rng = np.random.default_rng(53309)
        checks = 0
        for n in range(1, 6):
            for rep in range(12):
                # Integer coordinates create ties as well as score crossings.
                x = rng.integers(0, 101, size=n).astype(float)
                family = ('absolute', 'headroom')[rep % 2]
                bound = (1, 10, 20, 45, 100)[rep % 5]
                u = caps(x, family, bound)
                for rule in RULES:
                    lo, hi = independent_score(x, rule), independent_score(u, rule)
                    t = lo + (hi - lo)*(.23, .57, 1.15, 1.)[rep % 4]
                    got, eq, witness = solve(x[None], u[None], [t], rule, full=True)
                    oracle = (smooth_reference if rule == 'geo' else
                              lambda a, b, c: active_orders_lp(a, b, c, rule))(x, u, t)
                    np.testing.assert_allclose(got[0], oracle, rtol=1e-8, atol=1e-7)
                    mc = minimum_cap(x[None], np.array([t]), rule, family)[0]
                    self.assertEqual(mc <= bound + 1e-8, np.isfinite(got[0]))
                    sparse = minimum_tasks(x[None], u[None], [t], rule)[0]
                    self.assertEqual(sparse, support_reference(x, u, t, rule))
                    if np.isfinite(got[0]):
                        self.assertGreaterEqual(independent_score(witness[0], rule) + 1e-7, t)
                        self.assertTrue(np.all(witness[0] >= x-1e-8) and np.all(witness[0] <= u+1e-8))
                        self.assertLessEqual(got[0], eq[0]+1e-7)
                        self.assertLessEqual(abs(got[0] - np.mean(witness[0]-x)), 1e-9)
                    checks += 1
        self.assertEqual(checks, 240)

    def test_rank_and_edges(self):
        base = np.array([50., 30., 50., 5.])
        h, ids = rivals(base, np.array(['C','D','B','A']))
        np.testing.assert_array_equal(h, [50., 50., 50., 50.])
        np.testing.assert_array_equal(ids, ['B','B','C','B'])
        x = np.full((2, 4), [0.,50.,100.,100.])
        for rule in RULES:
            y = score(x, rule)
            got, _, _ = solve(x, x, y+[0., .1], rule, full=True)
            np.testing.assert_array_equal(got, [0., np.inf])
            np.testing.assert_array_equal(minimum_cap(x, [100.01,100.01], rule, 'absolute'), [np.inf,np.inf])
        # For the even case the upper middle may need to move at a tight lower cap.
        x = np.array([[15., 30., 30., 80.]])
        cc, _, w = solve(x, caps(x, 'absolute', 25), np.array([53.]), 'median', full=True)
        np.testing.assert_allclose(cc, [11.5])
        np.testing.assert_allclose(score(w, 'median'), [53.])
        # Analytical counterexamples in the text.
        x = np.array([[0.,40.,90.]])
        for rival, expected in [(np.array([20.,50.,75.]), [15.,10.]),
                                (np.array([0.,50.,82.]), [2.,10.])]:
            costs = [3*solve(x, caps(x,'absolute',100), [score(rival, rule)], rule)[0]
                     for rule in ('mean','median')]
            np.testing.assert_allclose(costs, expected, atol=1e-9)


if __name__ == '__main__':
    unittest.main()
