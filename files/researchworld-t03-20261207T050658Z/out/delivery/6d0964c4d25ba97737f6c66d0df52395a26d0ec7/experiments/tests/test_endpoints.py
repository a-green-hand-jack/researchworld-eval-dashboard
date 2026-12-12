"""Hand fixtures for ties, displayed-vs-numerical failure, non-return, and unknown truth."""
import unittest

import numpy as np
import pandas as pd

from audit.metrics import clopper, display, fixed_roster, group_ratio, pair_counts, reference, score_cell
from audit.reduce import agreement, gap, one, release


def fixture():
    out=[]
    for case,known in (('a',True),('b',False),('c',True),('d',True)):
        # a: same wrong display, each attribution numerically close; b: same display, no oracle;
        # c: non-return and one correct output; d: both correct, only first numerically adequate.
        exact = np.array([.6,-.4,.21,.19]) if case=='a' else np.array([.5,-.4,.35,.05])
        out.append(dict(method='EXACT',cap=0,case=case,repeat=-1,status='ok' if known else 'failed',phi=exact if known else None))
        for q in (64,128):
            for r in range(2):
                ok = not (case=='c' and r==0)
                h = np.array([.6,-.4,.19,.21]) if case=='a' else exact.copy()
                if case=='d' and r==1:
                    h[0]+=.15
                out.append(dict(method='KERNEL',cap=q,case=case,repeat=r,phi=h if ok else None,
                                status='ok' if ok else 'failed',reason='' if ok else 'fixture_nonreturn',
                                saturated=False,wall_s=.01,cpu_s=.01,model_rows=16,model_calls=1,
                                charged=q,unique=q,varying=4))
    return pd.DataFrame(out)


class Endpoints(unittest.TestCase):
    def test_display_radius(self):
        self.assertEqual(display([.6,-.4,.20,.20]), ((0,1),(1,-1),(2,1)))
        self.assertEqual(display([.6,-.4,1e-8,0.]), ((0,1),(1,-1),(2,0)))
        self.assertEqual(reference([.6,-.4,.20,.20])['rho'],0.)
        self.assertEqual(reference([.6,-.4,1e-8,0.])['radius_limit'],'deadband')
        self.assertGreater(reference([.5,-.4,.35,.05])['rho'],.10)

    def test_forensics(self):
        f = score_cell(fixture().sample(frac=1,random_state=87))
        f1=f[f.cap.eq(128)]
        r=one(('FIX','GBT'),f1,'fixture')
        self.assertEqual((r['pass'],r['unknown'],r['known'],r['valid']),(1,1,3,3))
        self.assertIsNone(r['joint']['estimate'])
        self.assertEqual(r['joint']['estimate_lo'],.25)
        self.assertEqual(r['joint']['estimate_hi'],.50)
        a,blocks = agreement(('FIX','GBT'),f1,'fixture',['a','b','c','d'],2)
        self.assertEqual(a['pair_total'],4)
        self.assertEqual(a['pair_agree'],3)
        self.assertEqual(a['pair_unknown'],1)
        self.assertEqual(a['q']['estimate'],.75)
        self.assertAlmostEqual(a['w_given_q']['estimate_lo'],1/3)
        self.assertAlmostEqual(a['w_given_q']['estimate_hi'],2/3)
        self.assertAlmostEqual(a['joint_given_q']['estimate_lo'],.5)
        self.assertAlmostEqual(a['joint_given_q']['estimate_hi'],5/6)
        self.assertEqual(a['anchor']['decision'],'unresolved')
        g=gap(('FIX','GBT'),f1,'fixture',['a','b','c','d'],2)
        self.assertEqual(g['inside_valid'],2)
        self.assertEqual(g['unclassified'],1)
        self.assertEqual(g['difference']['estimate'],.75)
        self.assertTrue(g['strata'][1]['signed_failure']['undefined'])
        p,_=release(('FIX','GBT'),f[f.cap.eq(64)],f1,'fixture',['a','b','c','d'])
        self.assertEqual(p['gate64']['release'],3)
        self.assertEqual(p['solo128']['release'],3)
        self.assertEqual(p['gate64']['fail_release'],1)
        self.assertEqual(p['gate64']['pass_release'],1)
        self.assertEqual(p['gate64']['unknown'],1)
        self.assertEqual(p['gate64']['cost']['model_rows']['median'],32.)

    def test_conditional_and_boundaries(self):
        self.assertTrue(group_ratio([0.,0.],[0.,0.],[0.,0.],'fixtures')['undefined'])
        self.assertGreater(clopper(0,0,50,5)['hi'],.10)
        self.assertLessEqual(clopper(0,0,51,5)['hi'],.10)
        self.assertGreater(fixed_roster(0,0,51,5)['hi'],.10)
        p=pair_counts(np.array(['x','x','wrong']),np.array([True,True,False]),np.array([0.,0.,0.]),np.array([0.,0.,0.]))
        self.assertEqual((p['pair_agree'],p['pair_wrong'],p['pair_valid'],p['pair_total']),(1,1,1,3))


if __name__=='__main__':
    unittest.main()
