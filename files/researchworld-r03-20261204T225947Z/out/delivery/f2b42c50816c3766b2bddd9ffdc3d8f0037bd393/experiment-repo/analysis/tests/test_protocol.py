import unittest

import numpy as np

from design import Replay, folds, pooled_panel, tail_mean, task_partitions, train_test
from ingest import get_endpoint
from models import Covariance, DirectRidge, Factor, query_view
from tuning import row_losses


class Protocol(unittest.TestCase):
    def setUp(self):
        g = np.random.default_rng(7219)
        self.x = g.uniform(0,1,(29,8))
        self.x[g.random(self.x.shape)<.16] = np.nan
        self.f = np.repeat(np.arange(7),[5,5,4,4,4,4,3])

    def test_matching(self):
        a,b = folds(self.f,5,1).values()
        tr1, te1 = zip(*train_test(a,1,True))
        tr2, te2 = zip(*train_test(b,1,False))
        self.assertEqual(list(map(len,tr1)),list(map(len,tr2)))
        self.assertEqual(list(map(len,te1)),list(map(len,te2)))
        self.assertEqual(len(np.unique(np.concatenate(te1))),len(self.x))
        for tr,te in zip(tr1,te1,strict=True):
            self.assertFalse(set(self.f[tr]) & set(self.f[te]))

    def test_tail_mass(self):
        self.assertAlmostEqual(tail_mean(np.array([1,2,3,4,5])),(5+.25*4)/1.25)
        self.assertAlmostEqual(tail_mean(np.array([1,2,3.])),3)
        np.testing.assert_allclose(tail_mean(np.array([[0,2,3],[4,5,6]]),axis=1),[3,6])

    def test_endpoint_signed(self):
        r = dict(task_name='t',dataset_revision='c',scores={'test':[dict(main_score=-.2,
                 cosine_spearman=-.2,hf_subset='en',languages=['eng-Latn'])]})
        m = dict(task='t',revision='c',split='test',subset='en',metric='cosine_spearman',lower=-1,upper=1)
        self.assertEqual(get_endpoint(r,m),('ok',.4))
        self.assertEqual(get_endpoint(r,{**m,'revision':'d'})[0],'dataset_revision')
        self.assertEqual(get_endpoint(r,{**m,'subset':'de'})[0],'subset_language_not_unique')

    def test_mask_decode_and_schur(self):
        model = Covariance.fit(self.x)
        panel = [0,1,4]
        pred=model.predict(query_view(self.x,panel),panel)
        for row,est in zip(self.x,pred,strict=True):
            s=[j for j in panel if np.isfinite(row[j])]
            expected=model.mean.copy()
            if s:
                c = model.cov
                expected += c[:,s]@np.linalg.inv(c[np.ix_(s,s)])@(row[s]-model.mean[s])
            np.testing.assert_allclose(est,expected)
        s,j = panel[:2],panel[-1]
        xx = self.x[np.isfinite(self.x[:,panel]).all(axis=1)]
        old = model.predict(xx,s); new = model.predict(xx,panel)
        p = model.posterior(s)
        e = (xx[:,j]-old[:,j])[:,None]*p[:,j]/p[j,j]
        np.testing.assert_allclose(old+e,new,atol=1e-10)
        self.assertTrue(np.all(np.linalg.eigvalsh(model.cov)>0))

    def test_no_hidden_features(self):
        x = self.x.copy(); x[:,4:] = 1. - x[:,4:]
        s = [0,1,3]; t = [4,5,6,7]
        for fit in (Covariance.fit(self.x),Factor.fit(self.x,2,1,.4),DirectRidge(self.x,.03)):
            np.testing.assert_array_equal(fit.predict(x,s)[:,t],fit.predict(self.x,s)[:,t])

    def test_incremental_search_against_independent_solve(self):
        rep=Replay.fit(self.x,self.f,27)
        a=np.arange(5); t=np.arange(5,8)
        for scheme in ('blocked','row'):
            for operational in (False,True):
                for weight in (0,.5):
                    got, audits=rep.panel(scheme,a,None if operational else t,3,weight)
                    picked=[]
                    for i in range(3):
                        def check(j):
                            s=picked+[j]
                            tt=np.array([k for k in range(8) if k not in s]) if operational else t
                            group_by=np.unique(self.f)
                            empty=np.full(len(self.x),np.nan); obs=empty.copy()
                            for (tr,te),cv in zip(rep.inner[scheme],rep.fits[scheme],strict=True):
                                y=self.x[te]; mask=np.isfinite(y[:,tt]); n=mask.sum(axis=1)
                                good=n>0
                                term=(y[:,tt]-np.clip(cv.predict(y,s)[:,tt],0,1))**2
                                obs[te[good]]=np.nansum(term[good],axis=1)/n[good]
                                term=(y[:,tt]-cv.mean[tt])**2
                                empty[te[good]]=np.nansum(term[good],axis=1)/n[good]
                            g=[]
                            for f in group_by:
                                ok=(self.f==f)&np.isfinite(empty)
                                eb=empty[ok].mean() if ok.any() else 0.
                                ob=obs[ok].mean() if ok.any() else 0.
                                g.append((ob-eb)/(eb+.02**2))
                            return (1-weight)*np.mean(g)+weight*tail_mean(np.array(g))
                        best=min((int(j) for j in a if j not in picked),key=check)
                        self.assertEqual(got[i],best)
                        self.assertAlmostEqual(audits[i]['objective'],check(best),places=12)
                        picked.append(best)

    def test_partitions(self):
        r = task_partitions(np.array([f't{i}' for i in range(8)]),np.array(['A']*5+['B']*3))
        for a,t in r:
            self.assertEqual(set(range(8)),set(a)|set(t))
            self.assertFalse(set(a)&set(t))
        self.assertEqual(sorted(np.concatenate([t for _,t in r])),list(range(8)))


if __name__=='__main__':
    unittest.main()
