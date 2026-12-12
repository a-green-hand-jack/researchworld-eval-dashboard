"""Unit and exhaustive small-case tests: python -m unittest discover -s code."""
from itertools import combinations, product
import unittest
import numpy as np
from bt import Audit, Prefix, RIDGE, TOL, from_rows


class AuditTests(unittest.TestCase):
    def test_orientation_and_fixed_ties(self):
        a = np.array(['a','c','c','a','a']); b = np.array(['b','b','a','b','c'])
        y = np.array([1.,.5,0.,0.,1.]); v = np.array([1,0,1,1,0])
        d = from_rows(a,b,y,venue=v)
        rev = from_rows(b,a,1-y,venue=-v)
        for property in ['X','n','y','caps']:
            np.testing.assert_equal(getattr(d,property),getattr(rev,property))
        self.assertEqual(d.N,4)
        self.assertEqual(d.n.sum(),5)
        au = Audit(d)
        self.assertLess(au.err, 2e-9)
        self.assertAlmostEqual(au.theta[:3].sum(), 0.)
        edit = np.zeros(len(d.caps),int)
        edit[np.flatnonzero(d.caps)[0]] = 1
        y_new = d.y - edit[:len(d.X)] + edit[len(d.X):]
        tilts = y_new - d.y
        arbitrary = np.arange(d.X.shape[1])*.3
        np.testing.assert_allclose(d.gradient(arbitrary,d.y) - d.gradient(arbitrary,y_new), d.X.T @ tilts)
        theta, err = au.exact(edit)
        self.assertLess(np.linalg.norm(d.gradient(theta,y_new)), 2e-9)
        self.assertAlmostEqual(err, np.linalg.norm(d.gradient(theta,y_new)),places=13)

    def test_prefix_optimal(self):
        values = np.array([.3,-.1,.1,.2])
        caps = np.array([2,1,3,1])
        p = Prefix(values, caps)
        options = list(product(*(range(c+1) for c in caps)))
        for k in range(9):
            self.assertAlmostEqual(p.sum(k), max(z @ values for z in options if sum(z)<=k))
            self.assertAlmostEqual(p.sum(k), p.edits(k) @ values)
            self.assertTrue(np.all(p.edits(k) <= caps))

    def test_exhaustive_certificates_including_home_covariate(self):
        rng = np.random.default_rng(384)
        a = np.repeat(['a','a','a','b','b','c'], 3)
        b = np.repeat(['b','c','d','c','d','d'], 3)
        for home in [False,True]:
            for p in [.66,.81]:
                y = (rng.random(len(a)) <= p).astype(float)
                v = np.tile([1,1,-1],6) if home else None
                au = Audit(from_rows(a,b,y,venue=v))
                d = au.d
                # Enumerate all row subsets up to 3, collapsing duplicate strata.
                ids = np.repeat(np.arange(len(d.caps)),d.caps)
                for k in range(4):
                    exact = []
                    for edit in set(combinations(ids,k)):
                        edits = np.bincount(edit,minlength=len(d.caps))
                        t,err = au.exact(edits)
                        exact.append(t)
                        rad = au.radius(k)
                        delta = t - au.theta
                        if np.isfinite(rad):
                            self.assertLessEqual(np.sqrt(delta @ au.H @ delta) *au.M, rad + TOL + err/RIDGE)
                    exact = np.array(exact)
                    for i,j in combinations(au.rank,2):
                        t = au.target(i,j)
                        if t.safe(k):
                            self.assertTrue(np.all(exact[:,i]-exact[:,j] > 0))
                        if t.safe(k,use_box=False):
                            self.assertTrue(t.safe(k))
                        if not home and t.direct_index is not None and k <= d.caps[t.direct_index]:
                            ed = np.zeros(len(d.caps), dtype=int)
                            ed[t.direct_index] = k
                            td, _ = au.exact(ed)
                            self.assertAlmostEqual(td[i] - td[j], min(exact[:,i] - exact[:,j]), places=7)


if __name__ == '__main__':
    unittest.main()
