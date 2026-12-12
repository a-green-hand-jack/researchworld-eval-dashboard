"""Post-lock gp-IRT blend variance-axis sensitivity (no fitting or new queries)."""
import argparse
from dataclasses import replace
import json
from pathlib import Path

from summarize import BUDGETS, COVER, macro_rows, safe_json, write_csv
from dataio import load_scores, verify_or_fetch
from run import gp_weight
from scorestats import ENDPOINTS, endpoint_draw_values, load_panel, primary_inference
import numpy as np


DESIGNS = {'gpirt_anchor': ('irt_anchor','pirt_anchor',True), 'gpirt_srs': ('srs','pirt_srs',False)}


def source_variances(source):
    # Finite-population SRS variance conditional on one model's binary row is
    # (1/B - 1/N) times its variance across items. Retain gp's published 1/B
    # heuristic and 1/4 for anchors; only vary the sample-variance direction.
    return source.var(axis=0,ddof=1).mean(), source.var(axis=1,ddof=1).mean()


def recombine_gpirt(panel, column_variance, row_variance, fit):
    bias = fit['bias_mae_half_items']
    entries = []
    preds = panel.pred.copy()
    for model, (raw, pirt, cluster) in DESIGNS.items():
        w_col = gp_weight(column_variance, bias, panel.budget, cluster=cluster)
        w_row = gp_weight(row_variance, bias, panel.budget, cluster=cluster)
        locked = w_col*panel.pred[raw] + (1-w_col)*panel.pred[pirt]
        np.testing.assert_allclose(locked,panel.pred[model],rtol=0,atol=1.e-13)
        preds[model] = w_row*panel.pred[raw] + (1-w_row)*panel.pred[pirt]
        entries.append(dict(regime=panel.regime,benchmark=panel.benchmark,budget=panel.budget,fold=panel.fold,
                            method=model,n_source=len(panel.source),bias_mae_half_items=bias,
                            mean_item_variance_over_source_models=column_variance,
                            mean_source_row_variance_over_items=row_variance,
                            locked_raw_weight=w_col,within_row_raw_weight=w_row))
    return replace(panel, pred=preds, cache={}), entries


def sensitivity(cases, design, locked, raw, out):
    verify_or_fetch(raw)
    inventory = json.loads(Path(design).read_text())
    primary = json.loads(Path(locked).read_text())
    out.mkdir(parents=True,exist_ok=True)
    rows, weights, blocked = [], [], {}
    for regime, names in COVER.items():
        for name in names:
            full = load_scores(raw,name)
            for budget in BUDGETS[regime]:
                ps, alt = [], []
                for fold in range(5):
                    path = Path(cases)/regime/name/f'fold{fold}'
                    p = load_panel(path,name,regime,budget,inventory)
                    fit = json.loads((path/'fit.json').read_text())
                    col, row = source_variances(full[p.source])
                    np.testing.assert_allclose(col,fit['item_variance'],rtol=0,atol=1.e-13)
                    p_alt, meta = recombine_gpirt(p,col,row,fit)
                    ps.append(p)
                    alt.append(p_alt)
                    weights.extend(meta)
                draws = primary['draws'] if regime=='publisher' and budget==32 else min(p.n_draws for p in ps)
                if regime=='publisher' and budget==32:
                    for p in alt:
                        p.n_draws = draws  # use the locked prefix, never pick new draws from the alternative
                    blocked[name] = alt
                ours, support = endpoint_draw_values(ps,'audit_joint',draws)
                for method in DESIGNS:
                    old, s0 = endpoint_draw_values(ps,method,draws)
                    new, s1 = endpoint_draw_values(alt,method,draws)
                    assert support==s0==s1
                    for j,k in enumerate(ENDPOINTS):
                        rows.append(dict(regime=regime,benchmark=name,budget=budget,method=method,endpoint=k,draws=draws,
                                         audit_pp=ours[j],gpirt_locked_pp=old[j],gpirt_within_row_pp=new[j],
                                         gpirt_change_pp=new[j]-old[j],audit_minus_gpirt_locked_pp=ours[j]-old[j],
                                         audit_minus_gpirt_within_row_pp=ours[j]-new[j],n_rows=support[0],
                                         n_pairs=support[1],n_near_panels=support[2]))
    rows += macro_rows(rows,('regime','budget','method','endpoint'),counts={'n_rows','n_pairs','n_near_panels'})
    report, deletions = primary_inference(blocked)
    report['note'] = ('Post-lock sensitivity only. The primary compare-to-gp-IRT replaces only the gp-IRT anchor blend weight, '
                      'using source-row variance across items and the originally selected draw prefix. '
                      'Selection, target scores, items, p-IRT forecasts, bias heuristic, and the locked primary comparator are unchanged.')
    report['locked_primary_macro_reference'] = [r for r in primary['rows'] if r['benchmark']=='MACRO']
    report['precision_history_rule'] = 'Evaluate precision on the fixed primary draw prefix; no re-selection.'
    write_csv(out/'gp_variance_metrics.csv',rows)
    write_csv(out/'gp_variance_weights.csv',weights)
    write_csv(out/'gp_variance_deletions.csv',deletions)
    (out/'gp_variance_primary.json').write_text(json.dumps(safe_json(report),indent=2,allow_nan=False)+'\n')
    return report


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',default='data/raw')
    p.add_argument('--cases',default='cases')
    p.add_argument('--design',default='design/inventory.json')
    p.add_argument('--primary',default='summary/primary.json')
    p.add_argument('--out',default='work/gp-variance')
    a = p.parse_args()
    report = sensitivity(a.cases,a.design,a.primary,a.raw,Path(a.out))
    for r in report['rows']:
        if r['benchmark']=='MACRO':
            print(f"Within-row gp variance, {r['endpoint']}: {r['estimate_pp']:.6f} pp, "
                  f"MC-expanded [{r['expanded_lo_pp']:.6f}, {r['expanded_hi_pp']:.6f}] pp ({r['decision']})")
