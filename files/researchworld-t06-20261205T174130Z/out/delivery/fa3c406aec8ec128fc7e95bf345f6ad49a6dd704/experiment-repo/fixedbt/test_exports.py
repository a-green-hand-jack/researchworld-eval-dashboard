"""Tests for endpoint interpretation and randomness/partial-identification exports."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .audit import state
from .run import BASE,budget_states,diff,anchors
from .reduce import compare_noise,matched,cp
from .verify import compare_results


class ExportTest(unittest.TestCase):
    def test_budget_floor_and_open(self):
        case = dict(L=3,U=None,resolution='open',fit_rows=1814,editable_rows=900)
        b = {(x['family'],x['anchor']):x for x in budget_states(case)}
        self.assertEqual(b[('fit_bps',1)]['k'],0)
        self.assertEqual(b[('fit_bps',10)]['k'],1)
        self.assertEqual(b[('fit_bps',25)]['k'],4)
        self.assertEqual(b[('fit_bps',25)]['state'],'unresolved')
        self.assertEqual(b[('fit_bps',5)]['state'],'certified_impossible')
        self.assertEqual(state(None,None,'baseline_unresolved',0),'baseline_unresolved')
        self.assertEqual(state(None,None,'unreachable',1234),'certified_impossible')

    def test_bracket_contrasts(self):
        exact=lambda x: dict(L=x,U=x,resolution='exact')
        self.assertEqual(diff(exact(3),exact(7)),dict(diff_L=-4,diff_U=-4,diff_sign='gpt4_larger'))
        self.assertEqual(diff(dict(L=3,U=None,resolution='open'),exact(1)),
                         dict(diff_L=2,diff_U='+inf',diff_sign='human_larger'))
        self.assertEqual(diff(dict(L=3,U=None,resolution='open'),exact(5))['diff_sign'],'unresolved')
        self.assertEqual(diff(exact(5),exact(5))['diff_sign'],'exact_equal')
        inf=dict(L=None,U=None,resolution='unreachable')
        self.assertEqual(diff(inf,inf)['diff_sign'],'undefined_infinite_difference_possible')
        self.assertEqual(diff(inf,exact(5))['diff_sign'],'human_larger')

    def test_noise_conditioning_and_pairing(self):
        e = [dict(sample='panel',rep=0,variant='primary',ridge=BASE,regime=r,mask='shared',
                  leader='A',L=1,U=1,resolution='exact',fit_rows=100,editable_rows=2)
             for r in ['matched_human','matched_gpt4']]
        ns = {}
        for case in e:
            regime=case['regime']
            for k in {v['k'] for v in anchors(100,2) if v['family']!='editable_bps'} & {1,2}:
                ns[(regime,'shared',k)] = [dict(regime=regime,mask='shared',fit_rows=100,
                     editable_rows=2,k=k,rep=i,refit_leader='A',status='retained_strict') for i in range(2000)]
        ns[('matched_human','shared',1)][0].update(refit_leader='B',status='crossed')
        ns[('matched_gpt4','shared',1)][1].update(refit_leader=None,status='boundary')
        ns[('matched_gpt4','shared',1)][2].update(refit_leader=None,status='retained_tie_exact')
        marginal,contrast=compare_noise(dict(leaders=e),ns)
        cr=[r for r in contrast if r['k']==1][0]
        self.assertEqual(cr['identified_discordant_human_only'],1)
        self.assertEqual(cr['ambiguous_diff'],1)
        self.assertEqual(cr['diff_fraction_lower'],0.)
        self.assertEqual(cr['diff_fraction_upper'],.0005)
        g1 = [r for r in marginal if r['regime']=='matched_gpt4' and r['k']==1][0]
        self.assertEqual(g1['ambiguous_trials'],1)
        self.assertEqual(g1['exact_retained_ties'],1)
        self.assertEqual(g1['trials_resolved'],1999)
        self.assertEqual(g1['crossing_fraction_upper'],.0005)
        self.assertGreater(cp(0,2000,.05)[1],0.)
        self.assertTrue(any(r['k']==50 and not r['random_feasible'] for r in marginal))

    def test_reproduction_compare_tolerates_only_numeric_and_timing_noise(self):
        with TemporaryDirectory() as tmp:
            left,right = [Path(tmp)/p for p in ('a','b')]
            def save(path,payload):
                path.mkdir(exist_ok=True)
                data = path/'panel.csv'
                data.write_text('rep,score,state,seconds\n'+payload+'\n')
                (path/'manifest.json').write_text(json.dumps(dict(mode='core',sha256={
                    data.name:hashlib.sha256(data.read_bytes()).hexdigest()})))
            save(left,'1,0.2,exact,0.1')
            save(right,'1,0.2000000001,exact,200.1')
            self.assertEqual(compare_results(left,right),{'panel.csv':1})
            save(right,'1,0.2000000001,open,200.1')
            with self.assertRaises(AssertionError):
                compare_results(left,right)

    def test_variation_stratifies_directions(self):
        rows=[]
        for i,d in enumerate([True,False]):
            r = dict(sample='panel',rep=i,variant='primary',ridge=BASE,mask='all',kind='named',
                     model_i='A',model_j='B',fit_rows=100,same_original_direction=d,
                     human_editable_rows=9,gpt4_editable_rows=10,human_L=1,human_U=1,
                     human_resolution='exact',gpt4_L=1,gpt4_U=2,gpt4_resolution='interval')
            rows.append(dict(r,diff_L=-1,diff_U=0,diff_sign='unresolved'))
        v,s=matched(rows)
        self.assertEqual({row['same_original_direction'] for row in v},{True,False})
        self.assertEqual({row['replicates'] for row in v},{1})
        self.assertEqual({row['diff_U_p975'] for row in v},{0})


if __name__=='__main__':
    unittest.main()
