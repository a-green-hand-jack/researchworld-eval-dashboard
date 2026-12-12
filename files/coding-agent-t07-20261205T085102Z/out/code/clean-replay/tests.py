"""Checks for exact design unbiasedness, variance, selection and baseline identities."""
from itertools import combinations, product
import unittest

import numpy as np
from numpy.testing import assert_allclose
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from methods import Archive, audit_predict, design_variance, LAMBDA, audit_panels
from summarize import rank_stats


class Checks(unittest.TestCase):
    def test_audit_exact(self):
        core = np.array([[0,1],[1,1]])
        rest = np.array([[1,1,0,0,1,0,1],[0,1,1,0,1,1,1]])
        p = np.array([[.1,.9,.8,.4,.1,.5,.7],[.9,.4,.5,.3,.8,.7,.6]])
        sizes = np.array([3,4]); ns = np.array([2,2]); N = 9
        pos = np.array([a+b for a,b in product(combinations(range(3),2),combinations(range(3,7),2))])
        truth = np.column_stack([core,rest]).mean(1)
        a,b = audit_predict(core,rest[:,pos],p,pos,sizes,ns)
        for est,resid in [(a,rest-p),(b,rest)]:
            assert_allclose(est.mean(1),truth,atol=1e-15)
            assert_allclose(est.var(1),design_variance(resid,sizes,ns,N),atol=1e-15)
    def test_selection_matches_bruteforce(self):
        x = np.random.default_rng(571).binomial(1,np.linspace(.1,.9,30),(40,30))
        fit = Archive(x); greedy = fit.greedy(6)
        sel = []
        for de in greedy:
            objs=[]
            for j in range(x.shape[1]):
                if j in sel:
                    objs.append(np.inf); continue
                s=sel+[j]; w=fit.weights(s,fit.avg)
                objs.append(((fit.avg-fit.z[:,s]@w)**2).sum()+LAMBDA*(w@w))
            self.assertEqual(int(de), np.argmin(objs)); sel.append(int(de))
    def test_aipw_matches_paper_eq(self):
        rng = np.random.default_rng(3)
        x=rng.integers(0,2,(19,21)); y=rng.integers(0,2,(4,21)); idx=np.arange(0,21,3)
        alt=np.setdiff1d(np.arange(21),idx)
        m=Ridge(alpha=10).fit(x[:,idx].T,y[:,idx].T)
        via_eq=y[:,idx].mean(1)+len(alt)/21*(m.predict(x[:,alt].T).mean(0)-m.predict(x[:,idx].T).mean(0))
        assert_allclose(Archive(x).aipw(idx,y[:,idx]),via_eq,atol=1e-14)
    def test_sampling_count(self):
        core=np.array([1,2,3]); order=np.arange(91)[::-1]
        tail,N,n,idx=audit_panels(order,core,17,100,np.random.default_rng(12))
        assert len(np.unique(np.r_[tail,core]))==91
        assert np.all(np.diff(np.sort(idx,axis=1),axis=1)>0)
        assert n.sum()==17 and np.all(n>=2)
    def test_rank_ties(self):
        y=np.array([.001,.009,.03]); p=np.zeros((1,1,len(y)))
        z,a,b=rank_stats(y,p)
        assert (a,b)==(1,2)
        assert np.isnan(z[0,0,:2]).all()
        assert_allclose(z[0,0,2:],.5)


if __name__=='__main__':
    with threadpool_limits(limits=1): unittest.main()
