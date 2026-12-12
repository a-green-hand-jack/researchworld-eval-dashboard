"""Exact finite-population and pinned-reference checks; no archive outcomes read."""
from itertools import permutations, product
import unittest

import numpy as np
import torch
from scipy.optimize import minimize
from scipy.stats import kendalltau, spearmanr
from sklearn.linear_model import Ridge

from sparse_eval import irt,methods as m
from sparse_eval.data import Vault, balanced
from sparse_eval.metrics import rank_summary, t_bound, tie_labels
from sparse_eval.analyze import agg_methods, paired_rmse
from sparse_eval.publisher import pairweights


class Estimators(unittest.TestCase):
    def test_exact_design(self):
        h = (np.arange(4),np.arange(4,7))
        x = np.arange(7)[:,None]/3-1
        mu = np.array([.2,.3,.5,.8,.2,.4,.6])
        f = m.Features(x,mu,h)
        y = np.asarray(list(product((0,1),repeat=7)))
        P = []
        for aa,bb in product(permutations(h[0],2),permutations(h[1],2)):
            d = m.Draw(np.r_[aa,bb],h,(2,2))
            p = m.focal(f,d,y[:,d.ids],.1,.75,.1,matched=True)
            pp = (p['one_way_audit']+p['reverse_audit'])/2
            np.testing.assert_allclose(p['strat_crossfit'],pp,atol=2e-15,rtol=0)
            np.testing.assert_allclose(((p['one_way_audit']-y.mean(axis=1))**2+(p['reverse_audit']-y.mean(axis=1))**2)/2-
                (pp-y.mean(axis=1))**2,(p['one_way_audit']-p['reverse_audit'])**2/4,atol=2e-15,rtol=0)
            fixed = m.focal(f,d,y[:,d.ids],.1,0.,.1,matched=True)
            np.testing.assert_allclose(fixed['strat_crossfit'],(fixed['one_way_audit']+fixed['reverse_audit'])/2,atol=2e-15,rtol=0)
            np.testing.assert_allclose(fixed['strat_crossfit'],fixed['fixed_mean_diff'],atol=0,rtol=0)
            P.append(pp)
        np.testing.assert_allclose(np.mean(P,axis=0),y.mean(axis=1),atol=2e-15,rtol=0)

    def test_four_way_uneven(self):
        h = (np.arange(7),)
        f = m.Features(np.arange(7)[:,None]/3-1,np.linspace(.3,.9,7),h)
        y = np.array([[0,0,0,1,1,1,0],[1,0,1,0,1,0,0],[0,1,1,1,1,0,0]])
        scored = []
        for inds in permutations(h[0],6):
            d = m.Draw(np.array(inds),h,(6,))
            pred = m.focal(f,d,y[:,d.ids],.1,.8,four=True)
            scored.append(pred['strat_crossfit_four'])
            q = m.focal(f,d,y[:,d.ids],.1,0.,four=True)
            np.testing.assert_allclose(q['strat_crossfit_four'],q['fixed_mean_diff'],atol=2e-15,rtol=0)
        np.testing.assert_allclose(np.mean(scored,axis=0),y.mean(axis=1),atol=2e-14,rtol=0)

    def test_census_and_constant_features(self):
        y = np.arange(16).reshape(4,4)%2
        d = m.Draw(np.arange(4),(np.arange(4),),(4,))
        f = m.Features(np.empty((4,0)),np.ones(4),d.strata)
        p = m.focal(f,d,y,.1,1.,.1,matched=True,four=True)
        for x in p.values():
            np.testing.assert_allclose(x,y.mean(axis=1),atol=1e-15,rtol=0)

    def test_aipw_pinned_equation_and_code(self):
        g = np.random.default_rng(512)
        source = g.integers(0,2,(13,77))
        ids = g.choice(77,10,replace=False)
        rem = np.setdiff1d(np.arange(77),ids)
        y = g.integers(0,2,(25,len(ids)))
        p,q = m.aipw(source,m.source_gram(source),ids,y)
        eq = []; code = []
        for row in y:
            rr = Ridge(alpha=10).fit(source[:,ids].T,row.reshape(-1,1))
            fp,fc = rr.predict(source[:,ids].T).ravel(),rr.predict(source[:,rem].T).ravel()
            mass = len(rem)/77
            eq.append(row.mean()+mass*(fc.mean()-fp.mean()))
            code.append(fc.mean()+mass*(row-fp).mean())
        np.testing.assert_allclose(p,eq,atol=3e-15,rtol=0)
        np.testing.assert_allclose(q,code,atol=3e-15,rtol=0)
        np.testing.assert_allclose(m.aipw(source,None,ids,y),(p,q),atol=3e-15,rtol=0)

    def test_anchor_fidelity(self):
        x = np.random.default_rng(19).integers(2,size=(45,31))
        x[:,0] = 1
        with np.errstate(invalid='ignore',divide='ignore'):
            ref = np.nan_to_num(np.corrcoef(x,rowvar=False),nan=0.)
        dist = m.anchor_dist(x)
        np.testing.assert_allclose(dist,1-ref,atol=6e-7,rtol=0)
        ids,w,_ = m.anchor_fit(dist,11,555)
        ref_lab = np.argmax(ref[ids,:],axis=0)
        a = ref[ids,:]
        ties = (abs(a-a.max(axis=0))<6e-7).sum(axis=0)>1
        self.assertTrue(np.all(np.argmin(dist[ids,:],axis=0)[~ties]==ref_lab[~ties]))
        self.assertEqual(len(np.unique(ids)),11)
        self.assertAlmostEqual(w.sum(),1.)

    def test_irt_equivalent_dense_objective_gradient(self):
        torch.set_num_threads(1)
        gen = torch.Generator().manual_seed(30)
        a,theta,b = [torch.randn(shape,dtype=torch.float64,generator=gen,requires_grad=True) for shape in ((32,10),(17,10),(32,1))]
        probs = torch.randint(2,(17,32),generator=gen,dtype=torch.float64)
        z = irt.vi_logits(a,theta,b)
        z0 = irt.vi_logits(a,theta,b,gather=True)
        torch.testing.assert_close(z,z0,rtol=0,atol=2e-14)
        bce = torch.nn.functional.binary_cross_entropy_with_logits
        g = torch.autograd.grad(bce(z,probs,reduction='sum'),(a,theta,b))
        g0 = torch.autograd.grad(bce(z0,probs,reduction='sum'),(a,theta,b))
        for v,w in zip(g,g0):
            torch.testing.assert_close(v,w,rtol=0,atol=5e-14)

    def test_irt_target_curve_and_nll(self):
        g = np.random.default_rng(2)
        a,b = g.normal(0,0.5,(95,10)),g.normal(0,0.04,95)
        y = g.integers(2,size=(5,55))
        src = a[:55],b[:55]
        def reference(t, yi):
            z = np.clip(t.reshape(1,-1,1)*src[0].T[None,:,:]-src[1][None,None,:],-30,30).sum(axis=1)
            p = (1+np.exp(-z))**-1
            return float(-(yi*np.log(p+1e-10)+(1-yi)*np.log(1-p+1e-10)).sum())
        tt = np.array([minimize(reference,np.zeros(10),args=(s,),method='BFGS').x for s in y])
        p0 = np.array([reference(t,s) for t,s in zip(tt,y)])
        gg,_ = irt.infer_abilities(y,*src)
        p1 = np.array([reference(t,s) for t,s in zip(gg,y)])
        np.testing.assert_allclose(p0,p1,rtol=0,atol=1e-7)
        v,_ = irt.pirt(a,b,np.arange(55),y)
        np.testing.assert_allclose(v,(y.sum(axis=1)+irt.item_curve(tt,a[55:],b[55:]).sum(axis=1))/95,atol=1e-6,rtol=0)

    def test_masked_query_only(self):
        gen = np.random.default_rng(23)
        x = gen.integers(2,size=(35,120))
        tr,te = ([dict(raw_row=i) for i in ii] for ii in (range(25),range(25,35)))
        a = Vault(x,tr,te)
        f = m.features(a.source(),23)
        ds,du = m.sample_pair(f,20,'mask')
        change = np.setdiff1d(np.arange(120),ds.ids)
        x2 = x.copy(); x2[np.ix_(range(25,35),change)] ^= 1
        b = Vault(x2,tr,te)
        f2 = m.features(b.source(),23)
        ds2,du2 = m.sample_pair(f2,20,'mask')
        np.testing.assert_array_equal(ds.ids,ds2.ids)
        np.testing.assert_array_equal(du.ids,du2.ids)
        np.testing.assert_array_equal(f.x,f2.x)
        va,vb = [m.focal(f,ds,v.queried(ds.ids),.1,1.) for v in (a,b)]
        np.testing.assert_array_equal(va['strat_crossfit'],vb['strat_crossfit'])
        self.assertTrue((a.score()!=b.score()).any())
        with self.assertRaises(AssertionError):
            a.queried(ds.ids)
        with self.assertRaises(AssertionError):
            b.queried(np.repeat(ds.ids[0],20))

    def test_rank_reference(self):
        y = np.array([2,4,4,7,9,18])
        g = np.array([[0,1,2,2,3,4],[1,2,3,3,2,1],[2,2,2,2,2,2],[-1,-2,-3,-4,-5,-6]])
        rk = rank_summary(g,y,850)
        for r,z in enumerate(g):
            if np.ptp(z)>0:
                self.assertAlmostEqual(rk['spearman'][r],spearmanr(y,z).statistic)
                self.assertAlmostEqual(rk['kendall'][r],kendalltau(y,z).statistic)
        self.assertEqual(rk['pair_loss'][2],50.)
        self.assertEqual(rk['pair_loss'][3],100.)
        self.assertTrue(np.isnan(rk['kendall'][2]))
        self.assertTrue(np.isnan(rank_summary(g,np.ones(6),850)['pair_loss']).all())
        self.assertAlmostEqual(t_bound([1,2,3])['estimate'],2.)

    def test_rank_lock_not_pair_pooling_or_tie_chaining(self):
        folds = [{'comp': {'pair_loss': np.array([2.5/4*100, np.nan])}},
                 {'comp': {'pair_loss': np.array([-6/24*100, -6/24*100])}}]
        byfold = agg_methods(folds, ['comp'], field_names=['pair_loss'])['comp']['pair_loss']
        np.testing.assert_array_equal(byfold,[18.75,-25.])
        self.assertEqual(100*(2.5-6)/(4+24), -12.5)
        z = tie_labels(np.array([0.,0.75e-12,1.5e-12]))
        np.testing.assert_array_equal(z,[0,0,1])

    def test_publisher_sensitivity_weight_and_rmse_contract(self):
        w=np.array([[2.,3.],[4.,5.]])
        a,b=np.array([0,0]),np.array([0,1])
        np.testing.assert_array_equal(pairweights(w,a,b,'once'),[[2,6],[4,20]])
        np.testing.assert_array_equal(pairweights(w,a,b,'product'),[[4,6],[16,20]])
        self.assertAlmostEqual(paired_rmse(np.tile([9.,4.],(5,1)),.95)['estimate'],1.)

    def test_balancing_order_invariance(self):
        d = {'p':[2,1], 'a':[2,5], 'x':[3,4], 'c':[1,1], 'b':[2,1]}
        self.assertEqual(balanced(d,3),balanced(dict(reversed(list(d.items()))),3))


if __name__=='__main__':
    unittest.main()
