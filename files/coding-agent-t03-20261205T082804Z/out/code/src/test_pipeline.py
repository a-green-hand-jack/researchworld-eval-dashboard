"""Boundary fixtures: independent Shapley sum, RF repeated-feature splits, audit reductions."""
from itertools import combinations, permutations
import math
import unittest

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from scipy.special import expit
from datasets import LogitPredictor
from game import Game, ForestExact, make_paths, reduce_vertices
from run import paths_for, BUDGETS
from summarize import K, EPS, Reducer, score, signed, cell


class Fixtures(unittest.TestCase):
    def test_known_games(self):
        p = 5
        q = np.array([.15, .1, -.2, .07, -.06])
        which = (np.arange(1 << p)[:, None] & (1 << np.arange(p))) != 0
        v = .4 + which @ q + .24 * which[:, 0] * which[:, 2] - .09 * which[:, 0] * which[:, 3] * which[:, 4]
        target = q.copy()
        target[[0, 2]] += .12
        target[[0, 3, 4]] -= .03
        np.testing.assert_allclose(reduce_vertices(v,p), target, atol=1e-14)
        # Explicit permutations of the whole player set, with a separate path calculator.
        paths = np.array(list(permutations(range(p))))
        def step(path, verts):
            s, out = 0, np.zeros(p)
            for j in path:
                out[j] = verts[s | (1<<j)] - verts[s]
                s |= 1<<j
            return out
        np.testing.assert_allclose(np.mean([step(path,v) for path in paths], axis=0), target, atol=1e-14)
        v2 = v + .09 * which[:,0] * which[:,3] * which[:,4]
        target[[0,3,4]] += .03
        for a in paths:
            np.testing.assert_allclose((step(a,v2)+step(a[::-1],v2))/2, target, atol=1e-14)

    def test_model_paths(self):
        rng = np.random.default_rng(99)
        X = rng.normal(size=(150,5))
        y = X[:,0]**2 + X[:,1]*X[:,3] > .5
        bg = X[:7]
        x = X[8]
        for model in (RandomForestClassifier(n_estimators=7,max_depth=5,min_samples_leaf=1,random_state=9,n_jobs=1).fit(X,y),
                      LogitPredictor(X,y,[0,1,2,3,4], [])):
            rf = not isinstance(model, LogitPredictor)
            game = Game(model,bg)
            c = game.case(x)
            paths = np.array(list(permutations(range(len(x)))))
            pot = []
            def pred(M):
                out = model.predict_proba(M)
                return (out[:,1] if rf else out).mean()
            for pp in paths:
                zz = bg.copy(); inc = x.copy(); prev = pred(zz)
                for j in pp:
                    zz[:,j] = x[j]
                    rhs = pred(zz)
                    inc[j], prev = rhs-prev, rhs
                pot.append(inc)
            expected = np.mean(pot,axis=0)
            np.testing.assert_allclose(c.marginals(paths,cache=True),pot,atol=1e-13)
            np.testing.assert_allclose(c.marginals(paths,cache=False),pot,atol=1e-13)
            exact = ForestExact(model,bg).exact(x) if rf else c.logistic_exact()
            np.testing.assert_allclose(exact, expected, atol=1e-13)
        tid, rev = paths_for(rng, 8)
        for b in BUDGETS:
            np.testing.assert_array_equal(rev[:b:2], tid[:b//2])
            np.testing.assert_array_equal(rev[1:b:2], tid[:b//2,::-1])

    def test_boundaries_and_pair_denominator(self):
        r = np.array([[.5,-.25,.125,.125,0],[.50,-.25,.1875,.0625,0],
                      [0.,0.,0.,0.,0.],[.50,-.25,.1875,.0625,0]])
        est = np.broadcast_to(r[:,None,None,None,None,:],(4,2,4,2,2,5)).copy()
        wrong = np.array([.50,.1875,.0,.0625,-.25])
        est[1,0,:,0,0,:] = wrong
        est[1,0,:,1,0,:] = wrong   # agreement, signed failure
        est[1,0,:,1,1,:] = wrong   # disagreement, first passes
        est[3,0,:,0,0,:] = [1.,-.25,.1875,.0625,0] # agreement but vector failure
        meta = dict(data='tiny',model='tiny',p=5,pilot=True,reps=2,audit_n=4,bg_n=1)
        raw = dict(estimate=est, reference=r, budget=BUDGETS,methods=('iid','reverse'),
                   timing_ms=np.ones((4,2,4,3)),heldout_ids=[5,4,6,8],test_ids=[6,5,8,4],bg_ids=[9])
        rows, gaps, cs = cell(meta, raw, 22)
        d = rows[0]
        self.assertEqual(d['eligible'],2)
        self.assertEqual(d['joint']['value'],.5)
        self.assertEqual(d['gate_coverage']['denom'],4)
        self.assertEqual(d['gate_coverage']['num'],3)
        self.assertEqual(d['gate_fail']['denom'],3)
        self.assertEqual(d['gate_fail']['num'],2)
        self.assertEqual(d['gate_signed_fail']['num'],1)
        self.assertEqual(rows[1]['delta_vs_iid']['value'],.5)
        self.assertEqual(d['mix_lo'],.25)
        self.assertEqual(d['mix_hi'],.75)
        self.assertIsNone(d['gate_fail']['lo'])
        self.assertIsNone(Reducer(4, 22).ratio(np.zeros(4),np.zeros(4))['value'])
        # Construct exactly 20% L1 increase in integer units and cross it with one ULP.
        ref = np.array([[10.,-5.,4.,1.,0.]])
        z = np.array([[14.,-5.,4.,1.,0.]])
        self.assertTrue(score(z,ref)['joint'][0])
        z[0,0] = np.nextafter(14., np.inf)
        self.assertFalse(score(z,ref)['joint'][0])
        self.assertEqual(signed(np.array([[1.,.7,EPS,0.]]))[1][0],False)


if __name__ == '__main__':
    unittest.main()
