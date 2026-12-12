import copy
import unittest

import numpy as np

from endpoints import one_case
from engine import METRICS, add_block, make_data, new_fit, run_block, torch
from inference import paired
from run import setup


def fake(points, fail=None, denom=100):
    rows = [[t,f,g,.1,.2]+[None]*(len(METRICS)-5) for t,f,g in points]
    return {'rows':rows,'first_nonfinite_evaluation':fail,'train_n':denom,'held_n':denom,
            'last_valid_update':rows[-1][0] if rows else None,'strata_n':{},'model_parameters':1,
            'cpu_seconds':1.,'wall_seconds':1.}


class Contract(unittest.TestCase):
    def test_datasets(self):
        for p,n in [(31,480),(7,19),(7,20)]:
            for topology in ('ordered','grouped'):
                x,y,yfit,train,held,strata,sha = make_data(p,n,123,topology)
                s = make_data(p,n,123,topology,shuffled=True)
                self.assertTrue(np.array_equal(np.unique(np.r_[train,held]),np.arange(p*p)))
                self.assertEqual(len(train),n)
                self.assertEqual(s[-1],sha)
                self.assertTrue(np.array_equal(np.sort(s[2]),np.sort(yfit)))
                self.assertEqual(0, len(strata[0]) if topology == 'grouped' else 0)
                self.assertEqual(strata[0].size, sum((v//p != v%p) and (p*(v%p)+v//p in train) for v in held))

    def test_signed_gap_and_exact_at_cap(self):
        q = one_case(fake([(0,0,0),(10,0,95),(20,99,95),(30,99,95),(40,99,95)]),40)
        self.assertEqual((40,30,-10,1,1,'both_without_delay'),
                         (q['F'],q['G'],q['D'],q['event_F'],q['event_G'],q['state']))

    def test_fresh_window_and_cadence(self):
        p = fake([(t,99,95) for t in range(0,61,10)])
        self.assertEqual(one_case(p,60,post_gate=True)['T_G'],30)
        self.assertEqual(one_case(p,60,'cadence20',post_gate=True)['T_G'],60)
        self.assertEqual(one_case(p,60,'stricter')['event_F'],0)

    def test_delay_absolute_sensitivity_and_reversal(self):
        p = fake([(t,100 if t >= 100 else 0,95 if 300 <= t < 340 else 0) for t in range(0,351,10)])
        e = one_case(p,350)
        self.assertEqual((0,1,'both_without_delay',2),(e['completed'],e['completed_absolute'],e['state'],e['held_reversal_checkpoints']))

    def test_failure_bounds(self):
        a = one_case(fake([(0,99,0),(10,99,0),(20,99,0)],30),50)
        self.assertEqual((20,None,30,50,'failure',None),
                         (a['F'],a['G'],a['G_lo'],a['G_hi'],a['state'],a['completed']))
        b = one_case(fake([],0),50)
        self.assertEqual((0,50),(b['F_lo'],b['F_hi']))

    def test_all_agreement_ci_and_pair_decomposition(self):
        a = one_case(fake([(t,99,0) for t in range(0,51,10)]),50) | {'split_sha256':'a'}
        b = one_case(fake([(t,99,95) for t in range(0,51,10)]),50) | {'split_sha256':'a'}
        cases = {(i,k):r for i in range(10) for k,r in [('a',a),('b',b)]}
        pairs,summary = paired(cases,range(10),'b-a','a','b','test','primary',('F','G','D','completed'),None)
        self.assertTrue(all(r['delta_F'] == 0 and r['delta_G'] == r['delta_D'] == -30 for r in pairs))
        e = summary[-1]
        self.assertEqual((0.,0.,0,0),(e['ci_low'],e['ci_high'],e['wide_only_n'],e['narrow_only_n']))
        self.assertLess(e['ci_exact_low'],0.)
        self.assertGreater(e['ci_exact_high'],0.)

    def test_optimizer_copy_and_insertion(self):
        p, width, block = 7, 8, 123
        model,opt = new_fit(p,width,block,.01,.3)
        x, _, y, train, *rest = make_data(p,24,block)
        torch.nn.functional.cross_entropy(model(x[train]),y).backward()
        opt.step()
        m,o = copy.deepcopy((model,opt))
        old_step = [v['step'].item() for v in o.state.values()]
        self.assertEqual(0.,add_block(m,o,x,p,4,block))
        self.assertEqual(old_step,[v['step'].item() for v in o.state.values()])
        np.testing.assert_array_equal(model(x).detach().numpy(),m(x).detach().numpy())
        spec = {'p':7,'train_n':24,'H':150,'lr':.03,'weight_decay':.2,'narrow':8,'wide':16}
        z = run_block(spec,1,'stage')
        self.assertEqual(z['gate_status'],'eligible')
        self.assertGreater(z['sham_matched_checkpoints'],1)
        self.assertGreater(z['arms']['late_add']['rows'][-1][13],0)


if __name__ == '__main__':
    setup()
    unittest.main()
