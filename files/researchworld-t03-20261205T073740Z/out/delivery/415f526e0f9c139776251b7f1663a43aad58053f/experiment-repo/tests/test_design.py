import itertools
from types import SimpleNamespace
import unittest

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import binom

from shap_audit.data import Encoder, rng
from shap_audit.deploy import make_threshold, release
from shap_audit.estimators import METHODS, allocation, block_ids, jackknife, plan, solve
from shap_audit.game import Game, GroupedTrees, RequestCache, design, display, exact_from_values, exhaustive_values, fidelity
from shap_audit.summarize import add_severity_ci, audit_counts, cp_high, cp_low, decision


class TestEstimators(unittest.TestCase):
    def test_complement_and_spend(self):
        for d in [10, 20]:
            for cap in [128, 256, 512]:
                for method in METHODS:
                    o = plan(method, d, cap, rng(900, d, cap))
                    slots, unique, cost = o.spend()
                    self.assertLessEqual(cost, cap * 16 + 17)
                    if method == 'permutation':
                        self.assertEqual(slots, 2 * (d - 1) * (cap // (2 * (d - 1))))
                        n = len(o.permutation) // 2
                        np.testing.assert_equal(o.permutation[:n, ::-1], o.permutation[n:])
                    else:
                        self.assertEqual(slots, cap)
                        self.assertEqual(unique, cap)
                        n, sizes = allocation(d, cap, method)
                        np.testing.assert_equal(n, np.bincount(o.strata, minlength=len(sizes)))
                        np.testing.assert_equal(o.masks[:, 0] ^ o.masks[:, 1], np.full(len(o.masks), (1 << d) - 1))
                        self.assertTrue(np.all(n <= sizes))
                        b = block_ids(o, rng(901, d, cap))
                        for h in range(len(n)):
                            blocks = b[o.strata == h]
                            if n[h] == sizes[h]:
                                self.assertTrue((blocks == -1).all())
                            else:
                                self.assertLessEqual(np.ptp(np.bincount(blocks, minlength=4)), 1)

    def test_additive_estimates(self):
        d, cap = 10, 256
        truth = np.arange(d) * .125 - .625
        for method in METHODS:
            o = plan(method, d, cap, rng(902, 1))
            vals = -.3 + (design(o.masks.ravel(), d) @ truth).reshape(o.masks.shape)
            v0, v1 = -.3, -.3 + sum(truth)
            estimate, _ = solve(o, vals, v0, v1)
            np.testing.assert_allclose(estimate, truth, atol=1e-12, rtol=0.)
            if method != 'permutation':
                sd, ranks, _ = jackknife(o, vals, v0, v1, rng(902, 2))
                np.testing.assert_equal(ranks, [d - 1] * 4)
                np.testing.assert_allclose(sd, np.zeros(d), atol=1e-12, rtol=0.)
                u = plan(method, d, (1 << d) - 2, rng(902, 3))
                phi, _ = solve(u, (-.3 + design(u.masks.ravel(), d) @ truth).reshape(u.masks.shape), v0, v1)
                np.testing.assert_allclose(phi, truth, atol=1e-12, rtol=0.)

    def test_with_interaction_full_regression(self):
        d = 5
        values = rng(907).normal(size=1 << d)
        truth = exact_from_values(values)
        for method in ('leverage', 'kernel'):
            p = plan(method, d, (1 << d) - 2, rng(907, 1))
            result, rank = solve(p, values[p.masks], values[0], values[-1])
            self.assertEqual(rank, 4)
            np.testing.assert_allclose(truth, result, atol=1e-12, rtol=0.)

    def test_half_with_request_cache(self):
        z = rng(903).normal(size=(16, 10))
        x = rng(903, 1).normal(size=10)
        g = Game(lambda x: expit(x.sum(axis=1)), x, z, np.arange(10))
        cache = RequestCache(g)
        a = plan('leverage', 10, 128, rng(903, 2))
        b = plan('leverage', 10, 128, rng(903, 3))
        for p in [a, b]:
            cache.evaluate(p.masks)
        unique = len(np.unique(np.concatenate((a.masks.ravel(), b.masks.ravel()))))
        self.assertLess(unique, 256)
        self.assertEqual(g.spend.rows, unique * 16 + 17)
        self.assertEqual(g.spend.calls, 4)


class TestOracle(unittest.TestCase):
    def test_repeated_group_path(self):
        # Tree has two columns from group 0 on a single path; some leaves are
        # unreachable for particular pairs even though their individual rules are attainable.
        tr = SimpleNamespace(
            children_left=[1, -1, 3, -1, 5, -1, -1], children_right=[2, -1, 4, -1, 6, -1, -1],
            feature=[0, -2, 1, -2, 2, -2, -2], threshold=[.5, -2., .5, -2., .5, -2., -2.],
            value=np.array([[.5,.5],[.9,.1],[.5,.5],[.6,.4],[.5,.5],[.2,.8],[.1,.9]])[:, None, :])
        forest = SimpleNamespace(estimators_=[SimpleNamespace(tree_=tr)])
        groups = np.array([0, 0, 1, 2, 3])
        z = np.array([[0, 1, 0, 0, 0], [1, 0, 1, 0, 1], [1, 1, 0, 1, 0]], dtype=np.float32)
        x = np.array([1, 1, 1, 0, 1], dtype=np.float32)
        score = lambda a: np.where(a[:,0] <= .5, .1, np.where(a[:,1] <= .5, .4, np.where(a[:,2] <= .5, .8, .9)))
        g = Game(score, x, z, groups)
        values = exhaustive_values(g)
        tree = GroupedTrees(forest, 'rf', groups, z)
        np.testing.assert_allclose(values, tree.coalition_values(x, np.arange(16)), atol=1e-14, rtol=0.)
        brute = np.zeros(4)
        for perm in itertools.permutations(range(4)):
            subset = 0
            for p in perm:
                nxt = subset | (1 << p)
                brute[p] += (values[nxt] - values[subset]) / 24
                subset = nxt
        phi, lo, hi = tree.explain(x)
        np.testing.assert_allclose([lo, hi], [values[0], values[-1]], atol=1e-14, rtol=0.)
        np.testing.assert_allclose(phi, brute, atol=1e-14, rtol=0.)
        np.testing.assert_allclose(exact_from_values(values), brute, atol=1e-14, rtol=0.)

    def test_commutes_with_group_masking(self):
        train = rng(905).integers(0, 50, size=(100, 4))
        x, z = train[0], train[1]
        encoder = Encoder(train, (1,))
        m = np.array([True, True, False, False])
        encoded_from_raw = encoder.transform(np.where(m, x, z))[0]
        direct = np.where(m[encoder.groups], encoder.transform(x)[0], encoder.transform(z)[0])
        np.testing.assert_array_equal(encoded_from_raw, direct)

    def test_signed_assignment(self):
        phi = np.array([2., -1., 1., -1., 0.])
        self.assertEqual(display(phi), (2, 3, 8))
        close_substitute = np.array([2., -1., .99, -1., 0.])
        self.assertNotEqual(display(phi), display(close_substitute))
        self.assertTrue(fidelity(close_substitute, phi)['wrong'])
        self.assertEqual(fidelity(close_substitute, phi)['regret'], 0.)
        opposite = np.array([2., 1., 1., -.99, 0.])
        self.assertAlmostEqual(fidelity(opposite, phi)['regret'], 2 / 5)
        self.assertEqual(display(np.zeros(5)), (1, 4, 7))


class TestAgreement(unittest.TestCase):
    def test_same_case_triplets_hand_counts(self):
        # AA are correct, BBB wrong, 11 unavailable. The AA pair has three wrong
        # thirds; each BB pair has one wrong and two correct thirds.
        labels = ['A'] * 2 + ['B'] * 3 + [None] * 11
        fits = pd.DataFrame([{'row': 0, 'repeat': i, 'label': label, 'valid': label is not None,
                             'wrong': label == 'B', 'regret': .1 if label == 'B' else 0.,
                             'overlap': 2, 'relative_linf': .1, 'relative_l2': .1, 'linf_sufficient': False,
                             'standalone_rows': 4113, 'nominal_slots': 256} for i, label in enumerate(labels)])
        refs = pd.DataFrame([{'exact_tie': False, 'tol_tie': False, 'zero_selected': False,
                              'near_zero_selected': False, 'gap_stratum': 'gt_05', 'separated': True}])
        rows, _ = audit_counts(fits, refs)
        r = rows.iloc[0]
        self.assertEqual((r.valid, r.agreements, r.wrong_agreements), (5, 4, 3))
        self.assertEqual((r.ordered_triplets, r.eligible_triplets, r.agreed_wrong_triplets, r.third_wrong_triplets),
                         (16 * 15 * 14, 24, 18, 12))
        self.assertAlmostEqual((r.agreed_wrong_triplets - r.third_wrong_triplets) / r.eligible_triplets, .25)


class TestSeverity(unittest.TestCase):
    def test_cluster_support_and_undefined_resamples(self):
        rec = {}
        add_severity_ci(rec, 'wrong_regret_mean', .04, np.array([np.nan, .04, .04]), 1)
        self.assertEqual(rec['wrong_regret_mean'], .04)
        self.assertEqual(rec['wrong_regret_mean_n_undefined'], 1)
        self.assertTrue(np.isnan(rec['wrong_regret_mean_lo']) and np.isnan(rec['wrong_regret_mean_hi']))
        add_severity_ci(rec, 'wrong_regret_mean', np.nan, np.array([np.nan] * 3), 0)
        self.assertTrue(np.isnan(rec['wrong_regret_mean']))
        self.assertEqual(rec['wrong_regret_mean_n_undefined'], 3)
        add_severity_ci(rec, 'wrong_regret_mean', .06, np.array([np.nan, .04, .08]), 2)
        self.assertAlmostEqual(rec['wrong_regret_mean_lo'], .041)
        self.assertAlmostEqual(rec['wrong_regret_mean_hi'], .079)


class TestDecision(unittest.TestCase):
    def test_threshold_lexicographic(self):
        rec = [{'score_gap': 1., 'tie_gap': i / 200} for i in range(200)]
        th = make_threshold(rec, 'gap')
        self.assertEqual(th['threshold'], [1., .35])
        self.assertEqual(sum(release(r, 'gap', th['threshold']) for r in rec), 130)
        self.assertFalse(release({'score_gap': None, 'tie_gap': .99}, 'gap', th['threshold']))

    def test_binomial_bounds_and_decisions(self):
        self.assertAlmostEqual(binom.cdf(12, 390, cp_high(12, 390, .05)), .05, places=13)
        self.assertAlmostEqual(binom.sf(389, 600, cp_low(390, 600, .05)), .05, places=13)
        self.assertTrue(np.isnan(cp_high(0, 0, .05)))
        self.assertEqual(decision(dict(risk_u95=.049, coverage_l95=.5, risk_lo=.01, coverage_hi=.7)), 'pass')
        self.assertEqual(decision(dict(risk_u95=.05, coverage_l95=.5, risk_lo=.01, coverage_hi=.7)), 'inconclusive')
        self.assertEqual(decision(dict(risk_u95=.10, coverage_l95=.5, risk_lo=.06, coverage_hi=.7)), 'out_of_spec')
