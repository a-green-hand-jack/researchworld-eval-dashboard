import itertools, unittest
import numpy as np, networkx as nx
from simulation import units_matrix, qvalues, linear_fit, interaction_fit, diagnostic, mean_y, M

class Checks(unittest.TestCase):
    def test_identification(self):
        q=np.ones(4); z=np.array([0,0,1,1]); y=np.array([1.,3.,4.,6.])
        for d in (1,2): self.assertAlmostEqual(linear_fit(q,z,y,d)[0]@y,3)
        self.assertIsNone(linear_fit(np.full(4,.5),z,y,1))
    def test_bias_and_kernel(self):
        z=np.array([0]*5+[1]*5); q=np.array([.1,.2,.3,.6,.7,.2,.25,.3,.55,.9]); y=mean_y(z,q,q,'quadratic')
        w=linear_fit(q,z,y,1)[0]; V,B,G=diagnostic(q,z)
        self.assertAlmostEqual(w@y-1,-B); self.assertGreaterEqual(B,G-1e-10)
        t=np.linspace(0,1,10001)
        for a in (0,1):
            ix=z==a; wa=w[ix]*(1 if a else -1)
            K=1-t-np.maximum(q[ix,None]-t,0).T@wa
            self.assertGreaterEqual(K.min(),-1e-12)
            self.assertAlmostEqual(np.trapezoid(K,t), (1-wa@q[ix]**2)/2,places=7)
    def test_snipe_ht_enumeration(self):
        g=nx.cycle_graph(5); A=nx.to_scipy_sparse_array(g,format='csr',dtype=float); deg=np.asarray(A.sum(axis=1)).ravel()
        for lab in (np.arange(5), np.array([0,0,1,1,2])):
            C=units_matrix(A,lab); k=np.diff(C.indptr); vals=[]
            for co in itertools.product([0,1],repeat=C.shape[1]):
                co=np.array(co); z=co[lab]; q,q2=qvalues(A,deg,z); y=mean_y(z,q,q2,'quadratic')+np.arange(5)*.31
                s=np.asarray(C@(2*co-1)).ravel(); s3=s+(s**3-(3*k-2)*s)/6
                ht=(np.dot(np.exp2(k[s==k]),y[s==k])-np.dot(np.exp2(k[s==-k]),y[s==-k]))/5
                vals.append([2*y@s3/5,ht])
            np.testing.assert_allclose(np.mean(vals,axis=0),[1,1],atol=1e-12)
    def test_degree_interaction_oracle(self):
        rng=np.random.default_rng(42); n=40; z=np.repeat([0,1],n//2); q=rng.uniform(.1,.9,n); h=rng.normal(size=n); h-=h.mean()
        y=mean_y(z,q,q,'heterogeneous',h)
        fit=interaction_fit(q,z,h,y); self.assertIsNotNone(fit)
        self.assertAlmostEqual(fit[0]@y,1,places=10)
    def test_conditional_variance_simulation(self):
        q=np.array([.2,.4,.8,.25,.35,.7]); z=np.array([0,0,0,1,1,1]); fit=linear_fit(q,z,np.zeros(6),1); w=fit[0]
        noise=np.random.default_rng(100).normal(size=(40000,6)); observed=np.var(noise@w)
        self.assertLess(abs(observed/(w@w)-1),.025)
    def test_bump_indistinguishable(self):
        z=np.array([0,1,0,1]); q=np.array([.4,.75,.1,.2]); q2=q
        np.testing.assert_array_equal(mean_y(z,q,q2,'bump_plus'),mean_y(z,q,q2,'bump_minus'))

if __name__=='__main__': unittest.main()
