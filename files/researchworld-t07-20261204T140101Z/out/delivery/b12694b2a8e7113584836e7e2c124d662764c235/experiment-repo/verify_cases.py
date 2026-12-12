"""Check every delivered panel's identity, budget, draws, and key coupled invariants."""
import argparse
import json
from pathlib import Path

import numpy as np

from dataio import load_scores, panels, verify_or_fetch
from scorestats import correlations, read_npz
from summarize import BUDGETS, COVER


def verify(raw, design, root, regimes):
    verify_or_fetch(raw)
    inventory = json.loads(Path(design).read_text())
    totals = {b: load_scores(raw,b).sum(axis=1).astype(np.int64) for b in inventory}
    n_cells = n_notes = n_rows = n_query_arrays = 0
    for regime in regimes:
        for b in COVER[regime]:
            for f,s,t in panels(inventory,b,regime):
                folder = Path(root) / regime / b / f'fold{f}'
                mem = read_npz(folder/'membership_truth.npz')
                fit = json.loads((folder/'fit.json').read_text())
                np.testing.assert_array_equal(s,mem['source_rows'])
                np.testing.assert_array_equal(t,mem['target_rows'])
                np.testing.assert_array_equal(totals[b][t],mem['target_totals'])
                np.testing.assert_equal(len(np.intersect1d(s,t)),0)
                groups = [set(x['validate']) for x in fit['inner_splits']]
                np.testing.assert_equal(sum(len(x) for x in groups),len(s))
                np.testing.assert_equal(set.union(*groups),set(s.tolist()))
                for split in fit['inner_splits']:
                    np.testing.assert_equal(set(split['train']),set(s.tolist())-set(split['validate']))
                for budget in BUDGETS[regime]:
                    n_cells += 1
                    d = json.loads((folder/f'b{budget}_design.json').read_text())
                    preds = read_npz(folder/f'b{budget}_predictions.npz')
                    q = read_npz(folder/f'b{budget}_queries.npz')
                    mechanism = read_npz(folder/f'b{budget}_mechanism.npz')
                    n, c, dd = int(mem['n_items']), budget//3, int(d['draws'])
                    for method,p in preds.items():
                        assert p.ndim==2 and p.shape[1]==len(t) and len(p) in (1,dd) and np.isfinite(p).all(), method
                        n_rows += p.size
                        alias = d['item_aliases'].get(method,method)
                        ids = q[alias]
                        real_budget = c if method=='core_only' else budget
                        assert ids.shape[-1]==real_budget and np.all(ids<n), (method,real_budget,n)
                        assert np.all(np.diff(np.sort(ids,axis=-1),axis=-1)>0), (method,'repeat')
                        if len(p)>1:
                            assert ids.shape[0]==dd
                        n_query_arrays += 1
                    for group, aliases in [('irt_weights', 'irt_anchor'),('correctness_weights','correct_anchor'),('core_weights','core_only')]:
                        assert q[group].shape == q[aliases].shape and np.all(q[group]>0)
                        np.testing.assert_allclose(q[group].sum(),1.,atol=1.e-12)
                    fine = [q[f'fine_stratum{i}'] for i in range(len(d['strata_sizes']))]
                    raw_bins = [q[f'raw_stratum{i}'] for i in range(len(d['raw_strata_sizes']))]
                    np.testing.assert_array_equal(np.arange(n),np.sort(np.concatenate([*fine,q['core_only']])))
                    np.testing.assert_array_equal(np.arange(n),np.sort(np.concatenate(raw_bins)))
                    if 'audit_coarse_joint' in preds:
                        h = d['audit_designs']['audit_coarse_joint']['h']
                        coarse = [q[f'coarse_stratum{i}'] for i in range(h)]
                        np.testing.assert_array_equal(np.arange(n),np.sort(np.concatenate([*coarse,q['core_only']])))
                    for method,meta in d['audit_designs'].items():
                        bins = coarse if 'coarse' in method else fine
                        ids = q[d['item_aliases'].get(method,method)]
                        np.testing.assert_array_equal(ids[..., :c],np.broadcast_to(q['core_only'],ids[..., :c].shape))
                        np.testing.assert_equal(sum(meta['counts'])+c,budget)
                        head = c
                        for group, count in zip(bins,meta['counts']):
                            assert min(2,len(group))<=count<=len(group)
                            assert np.isin(ids[...,head:head+count],group).all()
                            head += count
                        indep = mechanism[method+'__gap_independent_variance']
                        shared = mechanism[method+'__gap_variance']
                        cov = mechanism[method+'__gap_covariance']
                        np.testing.assert_allclose(indep-shared,2*cov,atol=2.e-14)
                    for mode in ('audit_', 'audit_coarse_'):
                        if mode+'joint' not in preds:
                            continue
                        for comparator in ('score','prop'):
                            a,bm = mode+'joint',mode+comparator
                            if d['audit_designs'][a]['counts']==d['audit_designs'][bm]['counts']:
                                np.testing.assert_array_equal(q[a],q[bm])
                                np.testing.assert_array_equal(preds[a],preds[bm])
                                n_notes += 1
                    if 'audit_nocore_source_mean' in preds:
                        delta = preds['audit_nocore_source_mean']-preds['stratified']
                        np.testing.assert_allclose(np.ptp(delta,axis=1),0.,atol=2.e-14)
                        raw_corr = correlations(mem['target_totals'],preds['stratified'])
                        corrected_corr = correlations(mem['target_totals'],preds['audit_nocore_source_mean'])
                        np.testing.assert_array_equal(raw_corr,corrected_corr)
    return dict(panel_budgets=n_cells, verified_predictions_including_excess_primary_draws=n_rows,
                matched_identical_allocation_checks=n_notes, method_acquisitions_checked=n_query_arrays)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',default='data/raw')
    p.add_argument('--design',default='work/design/inventory.json')
    p.add_argument('--cases',default='work/cases')
    p.add_argument('--regime', nargs='+', choices=tuple(COVER),default=list(COVER))
    a = p.parse_args()
    print(json.dumps(verify(a.raw,a.design,a.cases,a.regime),indent=2))
