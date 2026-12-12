"""Post-lock iteration-cap sensitivity for the one matrix with capped inner fits."""
import argparse
import json
from pathlib import Path

import numpy as np

from dataio import OPEN
from scorestats import (ENDPOINTS, PRIMARY, draw_averaged_contrast, load_panel, primary_inference)
from summarize import safe_json


def evaluate(locked, alternative, data):
    n_draws, benchmark = 32, 'mmlu_pro'
    l, a = Path(locked), Path(alternative)
    inventory = json.loads(Path(data).read_text())
    load = lambda root,b:[load_panel(root/'publisher'/b/f'fold{f}',b,'publisher',32,inventory) for f in range(5)]
    baseline = {b:load(l,b) for b in OPEN}
    alternative = load(a,benchmark)
    for x,y in zip(baseline[benchmark],alternative):
        np.testing.assert_array_equal(x.target,y.target)
        np.testing.assert_array_equal(x.source,y.source)
    orig, orig_ds, _ = draw_averaged_contrast(baseline,*PRIMARY,n_draws)
    replaced = {**baseline,benchmark:alternative}
    changed, changed_ds, _ = draw_averaged_contrast(replaced,*PRIMARY,n_draws)
    group, _ = primary_inference(replaced)
    caps, max_iterations, fit_selections = {}, {}, {}
    for label, path in [('locked',l),('doubled_cap',a)]:
        ds = [json.loads((path/'publisher'/benchmark/f'fold{f}'/'fit.json').read_text()) for f in range(5)]
        caps[label] = sum(not fit['converged'] for d in ds for fit in d['fits'] if fit['fold']!='outer')
        max_iterations[label] = max(fit['iterations'] for d in ds for fit in d['fits'])
        fit_selections[label] = [[d['dim'],d['ability_penalty']] for d in ds]
    contrasts = lambda x,y: {k:dict(locked=x[j],doubled_cap=y[j],change=y[j]-x[j]) for j,k in enumerate(ENDPOINTS)}
    return dict(note='Post-lock iteration-cap sensitivity only: replace MMLU-Pro publisher B=32 panels; fixed first 32 draws',
                n_inner_capped=caps,max_iterations=max_iterations,selected_dim_and_ability_penalty=fit_selections,
                mmlu_pro_audit_minus_gpirt_pp=contrasts(orig_ds[benchmark],changed_ds[benchmark]),
                publisher_macro_audit_minus_gpirt_pp=contrasts(orig,changed),
                replaced_matrix_macro_uncertainty=[d for d in group['rows'] if d['benchmark']=='MACRO'])


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--locked',default='work/cases')
    p.add_argument('--alternative',default='work/solver480')
    p.add_argument('--design',default='work/design/inventory.json')
    a = p.parse_args()
    print(json.dumps(safe_json(evaluate(a.locked,a.alternative,a.design)),indent=2,allow_nan=False))
