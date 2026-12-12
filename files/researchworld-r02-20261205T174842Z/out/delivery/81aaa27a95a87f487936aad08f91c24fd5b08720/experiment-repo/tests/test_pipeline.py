"""Boundary fixtures with independent answers and a generated end-to-end case."""
import unittest
from itertools import product
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy.special import gamma
from simplex_experiment.inference import (envelope, paired, coverage_difference, key,
                                          interval, policy_ci, JointBand, ALPHA_CONSTANT)
from simplex_experiment.oracle import analytic_example, lower_hull, free_matrix, free_result, shared_cutoff, CDF
from simplex_experiment.policies import (RADII, optimize, threshold, weighted_union, robust,
                                          tune_thresholds, offsets, squash)
from simplex_experiment.run import replicate, SMOKE, write_pq, NP_REGTEST
from simplex_experiment.reduce import (expected_policies, paired_rank_row, beta_fit_eligible,
                                       point_policy_rows)
from simplex_experiment.worlds import World, log_density, rng


class DesignTests(unittest.TestCase):
    def test_intrinsic_density_and_faces(self):
        comps = np.array([[.3,.2,.5], [.1,.15,.75]])
        a = np.array([2.,3.,4.])
        ref = [gamma(a.sum())*np.prod(z**(a-1))/np.prod(gamma(a))/2 for z in comps]
        np.testing.assert_allclose(np.exp(log_density(comps,a)),ref)
        np.testing.assert_equal(log_density(comps,np.ones(3)),0.)
        for i in range(6):
            w=World(i)
            for g in range(3):
                x,y=w.conditional(g,500,rng(0,i,0,0,g))
                self.assertTrue(np.isfinite(w.log_ratio(g,x,y)).all())
                np.testing.assert_allclose(y.sum(axis=1),1)
                self.assertTrue(np.min(y)>0)
        self.assertEqual(World(0).alpha[2].shape[1],1)
        self.assertEqual(World(4).alpha[2].shape[1],2)
        self.assertGreater(np.abs(World(4).alpha[2][:,0]-World(4).alpha[2][:,1]).max(),1.)

    def test_exchangeable_count_endpoints(self):
        score=np.arange(8)
        self.assertEqual(threshold(score,9),np.inf)
        self.assertEqual(threshold(np.arange(9),9),8)
        self.assertEqual(threshold(score,0),-np.inf)
        self.assertEqual(threshold([],1),np.inf)
        t=tune_thresholds(np.array([1.,2.,3.,4.]),4)
        np.testing.assert_equal(t,np.array([-np.inf,1,2,3,np.inf]))
        b=offsets(t[[0,2,4]])
        np.testing.assert_array_equal(squash(np.array([-.1,2.,1e9]))<=b,[False,True,True])
        cal=[np.array([0.,1.,2.,3.]),np.array([3.,4.]),np.array([])]
        np.testing.assert_equal(weighted_union(cal,50,0),[3,3,3])
        np.testing.assert_equal(weighted_union(cal,50,100),[2,4,np.inf])

    def test_weighted_union_direct_fractions(self):
        p=list(map(Fraction,['0.66','0.30','0.04']))
        def direct(cal,b,r):
            result=np.repeat(-np.inf,3)
            for j in range(3):
                weights=[(100-r)/Fraction(100) + (r/Fraction(100)/v if g==j else 0) for g,v in enumerate(p)]
                for g,test in enumerate(weights):
                    if not test:
                        continue
                    obs=sorted([(s,w) for w,arr in zip(weights,cal) if w for s in arr]+[(np.inf,test)])
                    cutoff=b/Fraction(100)*sum(w for _,w in obs)
                    cum=0
                    for s,w in obs:
                        cum+=w
                        if cum>=cutoff:
                            result[g]=max(s,result[g]);break
            return result
        for r in RADII:
            for b in (50,80,90,100):
                for cal in ([[],[0],[4]],[[0,0,1,2],[.1,2,4,4],[]],[[0,1,2],[3],[4,5]]):
                    cal=[np.array(e) for e in cal]
                    np.testing.assert_equal(direct(cal,b,r),weighted_union(cal,b,r))
        # A rare candidate at a heavy extreme can force a whole slice even
        # though the ordinary unweighted beta-quantile is finite.
        cal=[np.arange(66), np.arange(30), np.arange(1)]
        self.assertTrue(np.isinf(weighted_union(cal,96,30)[2]))
        self.assertTrue(np.isfinite(weighted_union(cal,96,0)[2]))

    def test_count_solver_exhaustive_small_lattices(self):
        for den,r,b in product(((2,4,6),(1,7,2),(4,4,4)),RADII,(50,75,90,100)):
            costs=[(np.arange(j+1)/j)**(1+i*.5) for i,j in enumerate(den)]
            k=optimize(costs,b,r)
            val=sum(c[j] for c,j in zip(costs,k))
            self.assertGreaterEqual(robust(k/np.array(den),r),b/100-1e-12)
            full=[]
            for js in product(*(range(i+1) for i in den)):
                if robust(np.array(js)/den,r)>=b/100-1e-12:
                    full.append(sum(c[j] for c,j in zip(costs,js)))
            self.assertAlmostEqual(val,min(full),places=13)

    def test_tie_projection_and_matched_support(self):
        # Both policies individually fail .92; independent policy mixing attains it.
        face=np.array([[1.,1.,.65],[.865,1.,1.]])
        band=np.stack([face,face-.02,np.minimum(1,face+.02)])
        b=np.tile([.30,.50],(3,1))
        self.assertTrue(np.max(robust(face,30)) < .92)
        est,mix,pess,support=envelope(band,b,.92)
        self.assertIsNone(pess)
        self.assertEqual(support,'unverified')
        self.assertIsNotNone(est[0])
        self.assertIsNotNone(est[1])
        self.assertIsNone(est[2])
        self.assertAlmostEqual(robust(mix@face,30),.92,places=7)
        val,_,_,status=envelope(band,b,.9999)
        self.assertEqual(status,'optimistic_infeasible')
        self.assertEqual(val,[None,None,None])
        a=np.array([[.9,.9,.9],[.88,.89,.9],[.92,.91,.9]])
        d=coverage_difference(a,a,30,np.array([[0,0,0],[-.001,-.003,-.002],[.001,.001,.001]]))
        np.testing.assert_allclose(d,[0,-.003,.001])

    def test_join_and_paired_direction(self):
        a=pd.DataFrame({'c0':[.9,.7]},index=[0,1])
        b=pd.DataFrame({'c0':[.8,.8]},index=[0,1])
        np.testing.assert_allclose(paired(a,b,['c0']).ravel(),[.1,-.1])
        with self.assertRaises(ValueError):
            paired(a,b.iloc[::-1],['c0'])
        with self.assertRaises(ValueError):
            paired(a,b.iloc[1:],['c0'])

    def test_constant_sample_region_and_propagation(self):
        n,m=2048,1644
        tail=1-(ALPHA_CONSTANT/m)**(1/(n-1))
        band=JointBand(4.,m)
        c=interval(np.repeat([[0.,1.,.40]],n,axis=0),critical=band,bounds=(0.,1.))
        np.testing.assert_allclose(c,[[0.,1.,.40],[0.,1-tail,.40-.40*tail],
                                     [tail,1.,.40+.60*tail]],rtol=1e-12,atol=1e-14)
        d=pd.DataFrame(dict(c0=np.linspace(.91,.98,n),c1=np.linspace(.80,.86,n),c2=np.zeros(n),
                            v0=np.linspace(.40,.50,n),v1=np.linspace(.33,.42,n),v2=np.zeros(n)))
        ci=policy_ci(d,critical=band)
        row=next(z for z in point_policy_rows('weak_diffuse',800,key('pooled_density'),d,ci)
                 if z['rho_eval']==30)
        self.assertTrue(row['c2_constant_sample'])
        self.assertTrue(row['v2_constant_sample'])
        self.assertAlmostEqual(row['c2_hi'],tail,places=13)
        self.assertAlmostEqual(row['v2_hi'],tail,places=13)
        self.assertAlmostEqual(row['robust_hi']-robust(np.r_[ci.face[2,:2],0.],30),.328*tail,places=13)
        self.assertGreater(interval(np.zeros(n),multiple=9,bounds=(0.,1.))[2],0.)
        np.testing.assert_allclose(interval(np.zeros(n),bounds=(-1.,1.))[1:],
                                   [-1+.005**(1/(n-1)),1-.005**(1/(n-1))])

    def test_continuous_rank_diagnostic_eligibility(self):
        ordinary=np.full(36,2.)
        self.assertTrue(beta_fit_eligible(ordinary))
        ordinary[28:30]=1.
        self.assertFalse(beta_fit_eligible(ordinary))

    def test_rank_gap_pairs_actual_cohort(self):
        common=dict(c0=[.98,.98],c1=[.93,.93],c2=[1.,.98],
                     n0=[9,9],n1=[9,9],n2=[4,4],
                     k0=[10,10],k1=[10,10],k2=[5,5],
                     v0=[.2,.2],v1=[.3,.3],v2=[1.,1.])
        quota=pd.DataFrame(common,index=[0,1])
        lat=quota.copy()
        lat['k2']=[4,4]
        lat['v2']=[.7,.6]
        lat['c2']=[.9,.9]
        r=paired_rank_row('dummy',22,lat,quota)
        self.assertEqual(r['n_outer'],2)
        self.assertAlmostEqual(r['delta_v2'],-.35)
        self.assertAlmostEqual(r['delta_burden'],-.35/3)
        self.assertAlmostEqual(r['delta_rare_rounded_quota'],-.20)
        self.assertAlmostEqual(r['delta_rounded_robust_slack'],-.0656)
        self.assertEqual(r['delta_full2'],-1)
        self.assertEqual(r['full_removed2'],2)
        self.assertLess(r['delta_full0_lo'],0)
        self.assertGreater(r['delta_full0_hi'],0)

    def test_oracle_exact_threshold_ties(self):
        t=[np.array(a) for a in [[0,0,2,5],[1,5,6],[1,2,2,7]]]
        v=np.linspace(0,10,17)
        pairs=[(a,v) for a in t]
        for rho,beta in product(RADII,[0.,.5,.75,.90,1.]):
            brute=min(cut for cut in np.r_[-np.inf,np.unique(np.concatenate(t)),np.inf]
                      if robust(np.array([CDF(s,cut) for s in t]),rho)>=beta-2e-15)
            self.assertEqual(shared_cutoff(pairs,beta,rho),brute)

    def test_oracle_hull_and_analytic(self):
        np.testing.assert_allclose(lower_hull(np.array([0.,.1,.1,.4,.5,1.,1.]),
                                            np.array([0.,.2,.4,.45,.46,.7,1.])),[[0,1],[0,.7]])
        curves=[np.array([[0.,1.],[0.,cost]]) for cost in [.3,.1,.95]]
        val,a,v=free_result(*free_matrix(curves,100),.9)
        np.testing.assert_allclose(a,[.9,.9,.9])
        self.assertAlmostEqual(val,.405)
        r=analytic_example()
        self.assertEqual(len(r),len(RADII))
        self.assertEqual(r[0]['analytic_a1'],0.)

    def test_full_generated_fixture(self):
        w=World(0)
        rows, fit, audit=replicate(w,0,SMOKE,deep=True,audit=True)
        self.assertEqual(len(rows),3*len(expected_policies()))
        self.assertEqual(len(audit),64)
        for n in (100,225,800):
            sel={(r['method'],r['beta'],r['rho_design']):r for r in rows if r['n_cal']==n}
            self.assertEqual(set(sel),expected_policies())
            a,b,c=[sel[key(m,90,r)] for m,r in [('pooled_density',0),('weighted_raw',0),('weighted_raw',100)]]
            s=sel[key('strict')]
            for g in range(3):
                self.assertEqual(a[f't{g}'],b[f't{g}'])
                self.assertEqual(s[f't{g}'],c[f't{g}'])
                self.assertEqual(int(a[f'c{g}']*NP_REGTEST),a[f'c{g}']*NP_REGTEST)
            self.assertEqual(sum(a[f'n{g}'] for g in range(3)),n)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'rep.parquet'
            write_pq(path,rows)
            read=pd.read_parquet(path)
            self.assertEqual(len(read),len(rows))
            self.assertEqual(read['world'].unique().tolist(),[w.name])
            self.assertEqual(read['rep'].unique().tolist(),[0])


if __name__=='__main__':
    unittest.main()
