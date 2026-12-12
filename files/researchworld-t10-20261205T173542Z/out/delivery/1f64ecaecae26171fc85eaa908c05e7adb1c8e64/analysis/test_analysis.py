"""Known-answer and end-to-end boundary cases; run with python -m unittest -v."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from numpy.testing import assert_allclose

from acquire import sha256
from controlled import controlled, target_rows
from design import Cell, F, MAIN_SEED, PILOT_SEED, b_c, draw, grid, legendre, references
from methods import (FitError, basis_features, fit_basis, fold_est, labeled, ppi,
                     practical, raw_basis, risk_weight, ssls, train_moments)
from run import build_table
from summarize import coverage, pair, read_cases


class AnalysisTests(unittest.TestCase):
    def test_cp_and_coverage(self):
        cp = labeled(np.array([[0.,0.,0.],[1.,1.,1.]]))['cp']
        assert_allclose(cp['lower'],[0,.025**(1/3)])
        assert_allclose(cp['upper'],[1-.025**(1/3),1])
        for p, category in [(.96,'at_least_nominal'),(.949,'nominal_compatible_within_resolution'),
                            (.94,'clear_undercoverage')]:
            x = np.arange(20000)<20000*p
            self.assertEqual(coverage(x)['calibration'],category)
        self.assertEqual(coverage(np.arange(20)<19)['calibration'],'inconclusive_resolution')

    def test_power_and_known_bounded_width(self):
        y = np.array([[0,1,1.],[0,1,1.]])
        l = np.array([[1,.25,.2],[.5,.5,.5]])
        u = np.array([[.9,.8,.6,.5],[.5,.5,.5,.5]])
        out = ppi(y,l,u)
        lam = (4/7)*np.mean((y[0]-y[0].mean())*(l[0]-l[0].mean()))/np.var(np.r_[l[0],u[0]],ddof=1)
        assert_allclose(out['ppi_plus']['power'],[lam,0.])
        self.assertLess(lam,0)
        self.assertTrue(out['ppi_plus']['fallback'][1])
        assert_allclose(out['ppi_plus_pkg']['power'],[0,0])
        b = out['ppi_hoeffding']
        assert_allclose(b['upper']-b['lower'],2*(np.sqrt(np.log(80)/8)+2*np.sqrt(np.log(80)/6)))

    def test_basis_and_duplicate_score(self):
        rng = np.random.default_rng(3)
        l,u = rng.uniform(size=(2,100)),rng.uniform(size=(2,200))
        tr = fit_basis(l,u)
        phi = basis_features(tr,np.concatenate((l,u),axis=1))
        assert_allclose(phi.mean(1),0,atol=1e-12)
        assert_allclose((phi.transpose(0,2,1) @ phi)/300,np.repeat(np.eye(5)[None],2,axis=0),atol=1e-12)
        B = practical(np.tile([0.,1.],25)[None],np.tile([0.,1.],25)[None],np.tile([0.,1.],125)[None])
        for m in ('risk_rule','cf_full','cf_cv'):
            assert_allclose(B[m]['estimate'],B['cf_affine']['estimate'])
            assert_allclose(B[m]['se2'],B['cf_affine']['se2'])
            assert_allclose(B[m]['rank'],0)
        C = practical(np.tile([0.,1.],25)[None],np.full((1,50),.5),np.full((1,250),.5))
        for m in ('ppi','ppi_plus','ssls','risk_rule','cf_affine','cf_full','cf_cv','post_strata'):
            assert_allclose(C[m]['estimate'],.5)
        with self.assertRaises(FitError):
            practical(np.ones((1,11)),np.ones((1,11)),np.ones((1,25)))

    def test_moment_penalty_matches_explicit_vectors(self):
        rng = np.random.default_rng(31)
        phi = rng.normal(size=(1,90,4))
        y = (phi[...,1]>0).astype(float)
        T, beta = train_moments(phi,y)
        A,B = phi[0,:,:1],phi[0,:,1:]
        Z = y[0]-.5
        size = len(Z)
        rho = .83
        def estimate_explicit(rows):
            r = rows.reshape(size,-1)
            G = r@r.T
            return max(0.,(G.sum()-np.trace(G))/(size*(size-1)))
        E = estimate_explicit(T[0,:,1:])
        J = estimate_explicit(Z[:,None,None]*A[...,None]*B[:,None,:])
        K = estimate_explicit(Z[:,None,None]*B[...,None]*B[:,None,:])
        trace = T[0,:,1:].var(0,ddof=1).sum()
        exact = np.clip((size*E-rho*J)/(size*E+trace+rho*K),0,1)
        assert_allclose(risk_weight(phi,y,T,beta,rho),exact)

    def test_ssls_matches_intercept_ols(self):
        c = next(c for c in grid() if c.law=='step' and c.n==50)
        y,l,u = draw(c,0,1,PILOT_SEED)
        p = np.c_[l,u]
        knots = np.quantile(p,[.2,.4,.6,.8],axis=1).T
        X = np.c_[np.ones(c.n),raw_basis(l,knots)[0]]
        xp = np.r_[1.,raw_basis(p,knots)[0].mean(0)]
        beta,_,rank,_ = np.linalg.lstsq(X,y[0],rcond=None)
        e = y[0]-X@beta
        rho = c.N/(c.n+c.N)
        est = ssls(y,l,u,rho)
        assert_allclose(est['estimate'],xp@beta)
        assert_allclose(est['se2'],(rho*(e@e)/(c.n-rank)+(1-rho)*np.var(y,ddof=1))/c.n)

    def test_controlled_pair_formula_by_scalar_enumeration(self):
        c = Cell(122,'controlled','fixture',10,15,1,q=1,beta=.07,delta=.12)
        y,l,u = draw(c,0,1,PILOT_SEED)
        obs = controlled(c,y,l,u)
        P,Q = legendre(2*l[0]-1,1),legendre(2*u[0]-1,1)
        b,C = b_c(c.q,c.beta,c.delta)
        assert_allclose(C,[[2*c.delta/np.sqrt(5),2*c.beta/np.sqrt(5)],
                          [2*c.beta/np.sqrt(5),2*np.sqrt(5)*c.delta/7]],atol=1e-12)
        T = P*(y[0]-.5)[:,None]
        rho = c.N/(c.n+c.N)
        for row in target_rows(c):
            d = np.diag([1.,row['t']]); pp = 0.; du = 0.
            Lf,Uf = c.n//F,c.N//F
            ell = c.n-Lf
            for j in range(c.n):
                for i in range(c.n):
                    if i//Lf != j//Lf:
                        pp += P[i]@d@T[j]
                for i in range(c.N):
                    if i//Uf != j//Lf:
                        du += Q[i]@d@T[j]
            theta = y.mean()+rho*(du/c.N-pp/c.n)/ell
            assert_allclose(obs[row['method']]['estimate'],theta)
            z = [np.outer(v,v)*(lab-.5) for v,lab in zip(P@np.sqrt(d),y[0])]
            gap=sum(np.sum(v*w) for i,v in enumerate(z) for j,w in enumerate(z) if i!=j)
            assert_allclose(obs[row['method']]['coupling_increment'],rho*rho*gap/(c.n*ell)/(c.n*(c.n-1)))

    def test_pair_join_failures_and_denominator(self):
        c = next(c for c in grid() if c.law=='step' and c.n==50)
        out = {
            'a': dict(estimate=np.array([.5,1,.6]),lower=np.array([.4,np.nan,.6]),upper=np.array([.6,1.,.7])),
            'b': dict(estimate=np.array([.5,.5,.5]),lower=np.array([.3,.4,.4]),upper=np.array([.7,.6,.6])),
        }
        tbl = build_table(c,'pilot',0,3,out,.5).take([4,3,0,5,1,2])
        with tempfile.TemporaryDirectory() as w:
            p = Path(w)/'cases.parquet'
            pq.write_table(tbl,p)
            record = dict(id=c.id,assigned=3,interval_methods=['a','b'],path=p.name,sha256=sha256(p))
            a = read_cases(Path(w),record)
            stats = pair(a['a'],a['b'])
            self.assertEqual(stats['assigned'],3)
            self.assertEqual(stats['common_produced'],2)
            self.assertEqual(stats['right_only_produced'],1)
            assert_allclose(stats['coverage_diff'],-2/3)
            assert_allclose(stats['width_ratio'],.3/.6)
            pq.write_table(tbl.take([0,1,2,3,4,4]),p)
            record['sha256'] = sha256(p)
            with self.assertRaisesRegex(ValueError,'Unmatched replicate IDs'):
                read_cases(Path(w),record)

    def test_grid_streams_and_population_support(self):
        cells = list(grid())
        self.assertEqual(len({c.stream for c in cells}),len(cells))
        self.assertEqual(len({c.id for c in cells}),len(cells))
        for c in cells:
            if c.lane == 'controlled':
                n = np.linspace(-1,1,10001)
                m = c.theta+legendre(n,1)@np.array([c.beta,c.delta])
                self.assertTrue(((m>=0)&(m<=1)).all())
                t0,t1,_ = target_rows(c)
                if c.law=='below':
                    self.assertGreater(t1['exact_var']-t0['exact_var'],0.)
                elif c.law.startswith('above'):
                    self.assertLess(t1['exact_var']-t0['exact_var'],0.)
                elif c.law=='rare_c':
                    rho = c.N/(c.n+c.N)
                    assert_allclose(t1['exact_coupling'],rho**2 * 5 * .45**2/(c.n*40))
                    assert_allclose(t1['v_fixed'],.05*.95/c.n)
                    self.assertGreater(t1['exact_var']-t0['exact_var'],0.)
                else:
                    self.assertEqual(t1['exact_coupling'],0.)
            if c.lane=='synthetic':
                r = references(c)
                self.assertLessEqual(r['v_score'],r['v_dictionary']+1e-15)
                self.assertLessEqual(r['v_dictionary'],r['v_affine']+1e-15)
        c = next(c for c in cells if c.lane=='synthetic')
        for a,b in zip(draw(c,64,1,MAIN_SEED),draw(c,64,4,MAIN_SEED)):
            assert_allclose(a[0],b[0])
        self.assertFalse(np.all(draw(c,64,1,PILOT_SEED)[1]==draw(c,64,1,MAIN_SEED)[1]))


if __name__=='__main__':
    unittest.main()
