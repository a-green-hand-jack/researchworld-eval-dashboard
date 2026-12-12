"""Small deterministic synthetic property tests; produces no research result."""
import itertools
import unittest
import unittest

import run  # configure single-thread numerical libraries first
import numpy as np
from scipy.special import expit

from dataio import rng
from models import ItemModel, single_thread
from run import predict_budget, QueryPanel
from sampling import allocate, analytic_variances, estimate, pair_indices
from scorestats import Panel, correlations, draw_averaged_contrast, group_weighted_values


class Properties(unittest.TestCase):
    def test_exhaustive_finite_population(self):
        y = np.array([[0, 1, 0, 1, 1, 0, 0, 1], [1, 1, 0, 1, 0, 1, 0, 0]])
        p = rng('test-cov').uniform(.05, .95, size=y.shape)
        bins = [np.array([1,2,3]), np.array([4,5,6,7])]
        count = np.array([2,2])
        ns = np.array([3,4])
        value = []
        for first, second in itertools.product(itertools.combinations(bins[0], 2), itertools.combinations(bins[1], 2)):
            ids = np.r_[first,second]
            value.append(estimate(y[:, :1], p[:,1:].sum(axis=1), y[:,ids], p[:,ids], ns, count, .75, 8))
        value = np.array(value)
        np.testing.assert_allclose(value.mean(axis=0), y.mean(axis=1), atol=1.e-14)
        va, vg, v_ind, cov = analytic_variances(y,p,bins,count,.75,np.array([0]),np.array([1]))
        np.testing.assert_allclose(va, value.var(axis=0), atol=1.e-14)
        np.testing.assert_allclose(vg, (value[:,0]-value[:,1]).var(), atol=1.e-14)
        np.testing.assert_allclose(v_ind-vg, 2*cov, atol=1.e-14)

    def test_discrete_allocation(self):
        ns = np.array([3,9,11,4])
        q = np.array([.5, 1.1, .4, .75])
        count = allocate(ns, 13, q)
        ref = min(((q*ns**2)/c).sum() for piece in itertools.product(*[range(2,s+1) for s in ns])
                  if sum(piece)==13 for c in [np.array(piece)])
        self.assertAlmostEqual(((q*ns**2)/count).sum(), ref)
        self.assertEqual(count.sum(), 13)

    def test_pair_boundaries(self):
        totals = np.array([0, 1, 1, 2, 3])
        i,j,count,ties,_ = pair_indices(totals, 100)
        self.assertEqual(count, 8)
        self.assertEqual(ties, 1)
        self.assertTrue(np.all((totals[j]-totals[i])<=2))

    def test_group_bootstrap_and_whole_draw_jackknife(self):
        truth = np.array([20, 21, 22])
        aa = np.array([[.2,.21,.22],[.211,.201,.22],[.25,.23,.21]])
        bb = np.array([[.201,.211,.212]])
        i,j,_,_,_ = pair_indices(truth,100)
        g = np.array(['a','a','b'])
        panel = Panel('publisher','test',32,0,truth,100,np.array([3,4]),np.arange(3),np.array(['x','y','z']),
                      g,g,dict(audit_joint=aa,gpirt_anchor=bb),dict(pair_i=i,pair_j=j),dict(draws=3))
        bms = {'test':[panel]}
        macro, _, _ = draw_averaged_contrast(bms, 'audit_joint','gpirt_anchor',3,leave_one=True)
        # Direct brute-force calculations on the retained draw arrays.
        diff = aa[:,i]-aa[:,j]
        errors = (aa-truth/100)**2
        gg = (bb-truth/100)**2
        for d in range(3):
            keep = np.arange(3)!=d
            direct = 100*np.array([np.sqrt(errors[keep].mean())-np.sqrt(gg.mean()), np.mean(diff[keep]>0)])
            np.testing.assert_allclose(macro[:,d],direct,atol=1.e-13)
        w = rng('cluster-weights','unit').exponential(size=(20,2))
        row_w = w[:,[0,0,1]]
        pair_w = np.stack([w[:,0],w[:,0]*w[:,1],w[:,0]*w[:,1]],axis=1)
        grouped = group_weighted_values(bms,('audit_joint',),3,n_boot=20,group_key='unit')['test']['audit_joint']
        np.testing.assert_allclose(grouped[0],100*np.sqrt((row_w@errors.mean(axis=0))/row_w.sum(axis=1)))
        np.testing.assert_allclose(grouped[1],100*(pair_w@(diff>0).mean(axis=0))/pair_w.sum(axis=1))

    def test_gp_variance_axes_distinguish_between_model_from_item_sampling(self):
        from gp_variance_sensitivity import source_variances
        x = np.array([[0,0,0,0],[1,1,1,1]])
        column, row = source_variances(x)
        self.assertEqual(column,.5)
        self.assertEqual(row,0.)

    def test_correlations_with_ties(self):
        from scipy.stats import spearmanr, kendalltau
        y = np.array([0,3,3,4,6])
        x = np.array([[0.,2.,2.,4.,3.],[0.,0.,0.,0.,0.],[.6,.8,.2,.65,.7]])
        r,t = correlations(y,x)
        for q in (0,2):
            self.assertAlmostEqual(r[q],spearmanr(y,x[q]).statistic)
            self.assertAlmostEqual(t[q],kendalltau(y,x[q],variant='b').statistic)
        self.assertTrue(np.isnan(r[1]) and np.isnan(t[1]))
        shifted = x+.031
        shifted[0,2] += 1.e-15
        np.testing.assert_array_equal(correlations(y,shifted)[0],r)
        np.testing.assert_array_equal(correlations(y,shifted)[1],t)

    def test_every_estimator_invariant_to_unqueried_truth(self):
        g = rng('test-query')
        b, n = 32, 112
        model = ItemModel(g.normal(size=(n,4)), g.normal(size=n))
        make = lambda m: (g.uniform(size=(m,n)) < expit(g.normal(size=(m,4)) @ model.slope.T + model.intercept)).astype(np.uint8)
        source, target = make(29), make(7)
        moments = {h: g.uniform(.1, .25, (5, 2, h)) for h in (4, 8)}
        loss = {k: np.r_[0., .01, .02, .03, .04] for k in ('ridge_anchor', 'ridge_forward')}
        tune = dict(item_variance=.18, bias_mae_half_items=.05, ability_penalty=1.)

        def apply(y):
            return predict_budget(QueryPanel(y), source, model, moments, loss, tune, b, 1, ('test',), ('test',))

        est, items, meta, _ = apply(target)
        for method in est:
            q = items[meta['item_aliases'].get(method, method)]
            if q.ndim > 1:
                q = q[0]
            wanted = b if method != 'core_only' else b//3
            q = np.broadcast_to(q, (len(target), wanted))
            mask = np.zeros(target.shape, dtype=bool)
            np.put_along_axis(mask, q, True, axis=1)
            self.assertTrue(np.all(mask.sum(axis=1) == wanted), method)
            altered = np.where(mask, target, 1-target)
            p2, _, _, _ = apply(altered)
            np.testing.assert_array_equal(est[method], p2[method], err_msg=method)


if __name__ == '__main__':
    single_thread()
    unittest.main()
