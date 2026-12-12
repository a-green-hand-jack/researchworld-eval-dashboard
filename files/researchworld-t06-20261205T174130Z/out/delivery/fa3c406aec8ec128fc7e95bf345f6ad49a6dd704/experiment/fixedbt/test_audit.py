"""Exhaustive small fixtures; no reliance on audited profile selection."""
from itertools import combinations, product
import unittest

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from .inputs import Rows
from .model import Editable, Schedule, noise_leader_result, sign
from .audit import case_audit


def rows_of(entries, names=('a','b','c')):
    a,b,y = [],[],[]
    for i,j,vs in entries:
        for v in vs:
            a.append(min(i,j)); b.append(max(i,j)); y.append(v if i<j else 1-v)
    return Rows(names,np.array(a),np.array(b),np.array(y),np.zeros(len(y),dtype=bool))


def independent_fit(rows, y, ridge):
    m = len(rows.names)
    d = np.eye(m)[rows.a]-np.eye(m)[rows.b]
    def objective(s):
        x = d@s
        return np.logaddexp(0,x).sum() - y@x + ridge*s@s/2, d.T@(expit(x)-y)+ridge*s
    r = minimize(objective,np.zeros(m),jac=True,method='BFGS',options={'gtol':1e-11})
    assert np.linalg.norm(objective(r.x)[1])<1e-6
    return r.x


class AuditTest(unittest.TestCase):
    def exhaustive(self, rows, edit_mask=None, ridge=.01, independent=False):
        model = Schedule.from_rows(rows,ridge)
        fit = model.refit()
        if independent:
            np.testing.assert_allclose(fit.scores,independent_fit(rows,rows.y,ridge),atol=3e-6)
        mask = rows.y!=.5 if edit_mask is None else edit_mask
        ed = Editable(model,rows,mask)
        valid = ed.ids
        profiles = []
        for xx in product(*(range(ed.capacity[ix]+1) for ix in valid)):
            p = np.zeros_like(ed.capacity)
            p[valid] = xx
            wins = ed.outcome(model,p)
            ff = model.refit(wins,start=fit.scores)
            self.assertTrue(ff.converged)
            if independent:
                edited_y = rows.y.copy()
                for c in np.flatnonzero(p):
                    ids = np.flatnonzero((ed.row_type==c)&mask)[:p[c]]
                    edited_y[ids] = 1-edited_y[ids]
                np.testing.assert_allclose(ff.scores,independent_fit(rows,edited_y,ridge),atol=3e-6)
            profiles.append((int(sum(xx)),ff,p))
        results = []
        for i,j in combinations(range(len(rows.names)),2):
            sgn = sign(fit,i,j)
            if sgn not in ('negative','positive'):
                continue
            a,b = (i,j) if sgn=='positive' else (j,i)
            c = case_audit(model,fit,ed,i,j,exact_cap=8192,calibration_steps=64)
            results.append(c)
            self.assertTrue(c['q_fit_ok'])
            self.assertGreater(c['q'],0)
            strict = [k for k,ff,_ in profiles if sign(ff,a,b)=='negative']
            true = min(strict) if strict else None
            self.assertEqual(c['U'],true)
            if true is None and c['resolution'] != 'unreachable':
                self.assertEqual(c['resolution'],'open')
                self.assertEqual(c['calibration'][-1]['status'],'numeric_boundary')
                self.assertTrue(any(sign(ff,a,b)=='boundary' for _,ff,_ in profiles))
            elif true is None:
                self.assertIsNone(c['L'])
            elif c['L'] != true:
                # A true tied profile can block numerical exhaustive certification.
                self.assertLess(c['L'],true)
                self.assertEqual(c['calibration'][-1]['status'],'numeric_boundary')
            for k,ff,_ in profiles:
                if k < c['q']-c['q_error']:
                    self.assertEqual(sign(ff,a,b),'positive')
                elif k <= c['q']-c['q_error']:
                    self.assertNotEqual(sign(ff,a,b),'negative')
            # Enumerate all actual minima, even those the audit never tries.
            for k in range(ed.M+1):
                profs = [(ff.scores[a]-ff.scores[b],p) for n,ff,p in profiles if n<=k]
                moment, pp = min(profs,key=lambda v:v[0])
                direct = (ed.winner==a)&(ed.loser==b)
                self.assertEqual(sum(pp[direct]), min(k,c['D']))
                self.assertFalse(np.any(pp[(ed.winner==b)|(ed.loser==a)]))
        return results

    def test_integer_boundary(self):
        rows = rows_of([(0,1,[1,1,1,0,.5])],('a','b'))
        c, = self.exhaustive(rows, independent=True)
        self.assertAlmostEqual(c['q'],1)
        self.assertEqual((c['L'],c['U']), (2,2))
        self.assertIn('tie_exact',{x['sign'] for x in c['boundary_profiles']})

    def test_exact_noise_tie(self):
        rows = rows_of([(0,1,[1,1,1,0,.5])],('a','b'))
        model = Schedule.from_rows(rows,.01)
        ed = Editable(model,rows,rows.y!=.5)
        w = ed.row_outcome(model,np.array([0]))
        ff = model.refit(w)
        self.assertEqual(noise_leader_result(0,ff,model,w),'retained_tie_exact')
        more = ed.row_outcome(model,np.array([0,1]))
        self.assertEqual(noise_leader_result(0,model.refit(more),model,more),'crossed')

    def test_twins_no_direct(self):
        rows = rows_of([(0,2,[1,1,1,1,0]),(2,1,[1,1,1,1,0])])
        results = self.exhaustive(rows, independent=True)
        c = results[0]
        self.assertAlmostEqual(c['q'],1.5)
        self.assertEqual((c['L'],c['U'],c['D'],c['resolution']),(4,4,0,'exact_twins'))

    def test_off_target_required(self):
        rows = rows_of([(0,2,[.5,.5]),(1,3,[.5,.5,.5]),(2,3,[1,1,0,1])],('a','b','c','d'))
        results = self.exhaustive(rows, independent=True)
        c = results[0]
        self.assertEqual(c['stratum'],'hard')
        self.assertEqual(c['D'],0)
        w = c['methods'][c['best_method']]['witness']['types']
        self.assertFalse(any(x in ('a','b') for p in w for x in p[:2]))

    def test_asymmetric_and_masked(self):
        rng = np.random.default_rng(204)
        for _ in range(26):
            properties = [(a,b,rng.choice([0.,.5,1.],size=rng.integers(1,4)))
                          for a,b in combinations(range(4),2) if rng.random()<.7]
            if not properties:
                continue
            rows = rows_of(properties,('a','b','c','d'))
            mask = (rows.y!=.5) & (rng.random(len(rows.y))<.75)
            self.exhaustive(rows,mask)


if __name__ == '__main__':
    unittest.main()
