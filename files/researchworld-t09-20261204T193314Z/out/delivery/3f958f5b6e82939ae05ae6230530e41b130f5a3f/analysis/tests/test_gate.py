import itertools
import math
from pathlib import Path
import unittest

import numpy as np
from scipy import integrate, sparse
from scipy.stats import norm

from gate.design import SPECS, closed_units, exposures, make_topology, partitions, random_streams, sbm
from gate.estimators import (M, Linear, affine_arm, basis, exact_exposure_estimators,
                             rarity_summary, residual_sign_factor, snipe_weights)
from gate.simulate import bump_rows, surface
from gate.summarize import GraphBootstrap, differences, paired_rare_bounds


def path(n):
    return sparse.diags_array([np.ones(n-1,dtype=np.int32)]*2,offsets=[-1,1],format='csr',dtype=np.int32)


def assignments(k):
    for x in itertools.product([0,1],repeat=k):
        yield np.array(x,dtype=np.int32)


class Audit(unittest.TestCase):
    def test_weight_kernel_and_quadratic(self):
        rng=np.random.default_rng(2601)
        for _ in range(70):
            q=rng.choice(np.arange(11)/10, size=rng.integers(4,40))
            a=affine_arm(q)
            self.assertIsNotNone(a.w)
            self.assertAlmostEqual(a.w.sum(),1)
            self.assertAlmostEqual(a.w@q,1)
            self.assertAlmostEqual(a.d, 1-a.w@(q*q))
            def kernel(t):
                return 1-t - a.w@np.maximum(q-t,0.)
            self.assertGreaterEqual(min(map(kernel,np.linspace(0,1,125))),-1e-12)
            self.assertAlmostEqual(integrate.quad(kernel,0,1,points=np.unique(q))[0],a.d/2)
            lin=2*q+3
            self.assertAlmostEqual(a.w@lin,5)
            self.assertAlmostEqual(a.w@(lin+M*(q-1)**2/2)-5,-M*a.d/2)

    def test_residual_sign_quadrature(self):
        for a in (0,.1,.3,.8,1.5,2.,3.,5.,10.):
            def integrand(x):
                v=math.exp(-abs(a*a+a*x))
                return (2*v/(1+v*v))**2*norm.pdf(x)
            obtained=residual_sign_factor(a)
            exact=integrate.quad(integrand,-14,14,epsabs=1e-12)[0]
            self.assertAlmostEqual(obtained,exact,delta=1e-5)

    def test_exact_endpoint_identification(self):
        self.assertEqual(affine_arm(np.array([])).status,'empty')
        a=np.ones(8)
        self.assertEqual(affine_arm(a).status,'endpoint_only')
        self.assertEqual(affine_arm(a).u,1/8)
        self.assertEqual(affine_arm(a*.8).status,'interior_constant')
        z=np.array([0,0,0,1,1,1,1,1],dtype=np.int32)
        g=sparse.csr_matrix(np.ones((len(z),len(z)),dtype=np.int32)-np.eye(len(z),dtype=np.int32))
        q,_,_=exposures(g,np.diff(g.indptr),z)
        for arm in (0,1):
            self.assertEqual(affine_arm(q[z==arm]).status,'interior_constant')
        def regression(q):
            x=basis(q,np.zeros(q.size),'quad')
            return Linear(x,np.array([1.,0.,0.]),x)
        self.assertFalse(regression(np.array([.2,.3,.2,.3])).ok)
        self.assertTrue(regression(np.array([.3,1.,.3,1.])).ok)
        self.assertTrue(regression(np.array([1.,1.])).ok)
        self.assertTrue(regression(np.array([.2,.3,.41])).ok)


class Estimators(unittest.TestCase):
    def test_exact_tail_and_snipe_enumeration(self):
        for labels in (np.arange(5),np.array([0,0,1,2,1])):
            adj=path(len(labels))
            d=np.diff(adj.indptr)
            units=closed_units(adj,labels)
            k=np.diff(units.indptr)
            s=rarity_summary(units)
            ht=[]; sn={x:[] for x in ('affine','quadratic','cubic')}
            seen=[]; n=1+labels.max()
            for coins in assignments(n):
                z=coins[labels]
                q,full,_=exposures(adj,d,z)
                self.assertTrue(np.array_equal(full, np.abs(units@(2*coins-1))==k))
                _,w3=snipe_weights(units,coins)
                seen.append(np.sum(full&(z==1)))
                for eps in assignments(len(labels)):
                    noise=2*eps-1
                    for mechanism,draw in sn.items():
                        y=surface(mechanism,z,q,None,None)+noise
                        draw.append(w3@y)
                        if mechanism=='quadratic':
                            h,j=exact_exposure_estimators(z,full,k,y)
                            if not full.any():
                                self.assertEqual(h,0.)
                                self.assertTrue(np.isnan(j))
                            ht.append(h)
            self.assertAlmostEqual(np.mean(seen),s['expected_full_each_arm'])
            self.assertAlmostEqual(np.mean(ht),1.)
            self.assertAlmostEqual(np.mean((np.array(ht)-1)**2),
                int(s['ht_exact_mse_numerator'])/s['ht_exact_mse_denominator'])
            for v in sn.values():
                self.assertAlmostEqual(np.mean(v),1.)

    def test_two_step_returns_and_isolate(self):
        p=path(3)
        z=np.array([1,0,1],dtype=np.int32)
        q,full,qt=exposures(p,np.diff(p.indptr),z,True)
        np.testing.assert_array_equal(q,np.zeros(3))
        np.testing.assert_array_equal(qt,np.ones(3)/2)
        adj=sparse.block_diag((p,sparse.csr_array((1,1),dtype=np.int32)),format='csr')
        z=np.array([1,1,1,0],dtype=np.int32)
        q,full,qt=exposures(adj,np.diff(adj.indptr),z,True)
        np.testing.assert_array_equal(q,np.ones(4))
        np.testing.assert_array_equal(qt,np.ones(4))
        self.assertTrue(np.all(full))

    def test_fixed_partitions_and_phase_seeds(self):
        s=SPECS[0]
        a,p,l=make_topology(s,Path('unused'))
        maps=partitions(s,p,l)
        self.assertTrue(np.array_equal(np.bincount(maps['aligned']),np.bincount(maps['shuffled'])))
        o,h,e=random_streams(s,'pilot',0,32)
        o2,h2,e2=random_streams(s,'primary',0,32)
        self.assertFalse(np.array_equal(o[0],o2[0]))
        self.assertFalse(np.array_equal(o[1],h[1]))
        self.assertFalse(np.array_equal(e,e2))
        b,_=sbm(s.n,2*s.degree,s.within,s.graph_seed)
        self.assertTrue(set(map(tuple,p)).issubset(set(map(tuple,b))))

    def test_fixed_bump(self):
        s=SPECS[-1]
        adj,p,l=make_topology(s,Path('unused'))
        rows=list(bump_rows(s,'bump',0,10,adj,np.diff(adj.indptr),partitions(s,p,l)))
        for row in rows:
            if row['support_event']:
                self.assertEqual(row['max_observed_gap'],0.)
                self.assertEqual(row['estimate_plus'],row['estimate_minus'])
            self.assertGreater(row['node_union_probability_lb'],0.)
        self.assertTrue(any(r['design']=='node' and r['support_event'] for r in rows))
        self.assertTrue(all(not r['support_event'] for r in rows if r['design']=='aligned'))


class MonteCarlo(unittest.TestCase):
    def test_own_and_joint_are_distinct(self):
        a=np.tile([4.,0.,np.nan],40)
        b=np.tile([0.,np.nan,2.],40)
        va,vb=np.isfinite(a),np.isfinite(b)
        gb=GraphBootstrap(len(a),199,27,'fixture')
        differences(gb,'test',dict(metric='mse'),a,b,va,vb)
        x={r['scope']:r for _,r,_ in gb.evaluate()}
        self.assertEqual(x['own']['estimate'],1.)
        self.assertEqual(x['joint']['estimate'],4.)
        self.assertEqual(x['own']['n'],80)
        self.assertEqual(x['joint']['n'],40)
        self.assertEqual(x['own']['n_joint'],40)
        lo,hi=paired_rare_bounds(np.ones(200,dtype=bool),np.ones(200,dtype=bool))
        self.assertLess(lo,0.)
        self.assertGreater(hi,0.)


if __name__=='__main__':
    unittest.main()
