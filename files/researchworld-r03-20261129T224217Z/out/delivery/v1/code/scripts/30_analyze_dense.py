"""Aggregate a dense-run directory into curves, floors, H1 gaps, k-needed and the pre-declared primary families.
python scripts/30_analyze_dense.py RESULTS_DIR OUT_PREFIX [--family-ks 2,5,10,20]
Per-model values are first averaged over all splits (and random draws) in which the model was held out.
"""
import os, sys, glob, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from stats import paired_boot, holm, boot_ci

rdir, pref = sys.argv[1], sys.argv[2]
KF = [2, 5, 10, 20]
fs = [f for f in sorted(glob.glob(os.path.join(rdir, '*.parquet'))) if '.floor.' not in f]
d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
d['group'] = d['group'].fillna('')
keys = ['group', 'selector', 'inference', 'k', 'model']
num = ['mse_std', 'mae_std', 'mse_raw', 'spearman', 'pair_acc', 'tq_tp', 'tq_fp', 'tq_fn', 'cover90', 'width90', 'cost', 'pred_mse_fa', 'cost_total']
num = [c for c in num if c in d.columns]
pm = d.groupby(keys, observed=True)[num].mean().reset_index()
pm['n_splits'] = d.groupby(keys, observed=True).size().values
print('splits', d.split.nunique(), 'models', d.model.nunique(), 'rows', len(d))

# ---------------------------------------------------------------- curves with bootstrap CI over models
rows = []
for (g, s, i, k), x in pm.groupby(['group', 'selector', 'inference', 'k'], observed=True):
    v = x.mse_std.values
    m, (lo, hi) = boot_ci(v, B=1000)
    tp, fp, fn = x.tq_tp.sum(), x.tq_fp.sum(), x.tq_fn.sum()
    rows.append(dict(group=g, selector=s, inference=i, k=k, n_models=len(v), rmse=np.sqrt(m), rmse_lo=np.sqrt(lo), rmse_hi=np.sqrt(hi),
                     rmse_raw=np.sqrt(x.mse_raw.mean()), mae=x.mae_std.mean(), spearman=x.spearman.mean(), pair_acc=x.pair_acc.mean(),
                     tq_f1=2 * tp / max(2 * tp + fp + fn, 1), cover90=x.cover90.mean() if 'cover90' in x else np.nan,
                     pred_rmse_fa=np.sqrt(x.pred_mse_fa.mean()) if x.pred_mse_fa.notna().any() else np.nan,
                     cost=x.cost.mean(), cost_total=x.cost_total.mean() if 'cost_total' in x else np.nan))
C = pd.DataFrame(rows)
C.to_csv(pref + '_curves.csv', index=False)

# ---------------------------------------------------------------- primary families
def pivot(sel, inf, k, g=''):
    x = pm[(pm.group == g) & (pm.selector == sel) & (pm.inference == inf) & (pm.k == k)].set_index('model').mse_std
    return x

out = []
G0 = ''
if (pm.group == '').any():
    # F1: selection
    comps = ['random', 'covered', 'maxvar', 'central', 'kmedoids', 'pivqr', 'greedy_ridge']
    fam = []
    for k in KF:
        a = pivot('greedyA', 'fa', k)
        for c in comps:
            if c not in set(pm.selector): continue
            b = pivot(c, 'fa', k)
            ix = a.index.intersection(b.index)
            m, ci, p = paired_boot((a[ix] - b[ix]).values)
            fam.append(dict(family='F1', k=k, comparator=c, diff_mse=m, lo=ci[0], hi=ci[1], p=p, n=len(ix),
                            rel=m / b[ix].mean()))
    f1 = pd.DataFrame(fam); f1['p_holm'] = holm(f1.p.values); out.append(f1)
    # F2: inference
    fam = []
    for k in KF:
        a = pivot('greedyA', 'fa', k)
        for c in ['ridge', 'avgz', 'knn', 'softimpute', 'svdimpute']:
            b = pivot('greedyA', c, k)
            if len(b) == 0: continue
            ix = a.index.intersection(b.index)
            m, ci, p = paired_boot((a[ix] - b[ix]).values)
            fam.append(dict(family='F2', k=k, comparator=c, diff_mse=m, lo=ci[0], hi=ci[1], p=p, n=len(ix), rel=m / b[ix].mean()))
    f2 = pd.DataFrame(fam); f2['p_holm'] = holm(f2.p.values); out.append(f2)
    # 2x2 selection x inference (random selector too)
    fam = []
    for k in KF:
        for s in ['random', 'greedyA']:
            for i in ['fa', 'ridge']:
                x = pivot(s, i, k)
                fam.append(dict(family='2x2', k=k, selector=s, inference=i, rmse=np.sqrt(x.mean())))
    pd.DataFrame(fam).to_csv(pref + '_2x2.csv', index=False)
    # F4: cost-aware vs cost-ignorant at equal total cost: per model, interpolate error-vs-cost curves per split-average
    ca = pm[(pm.group == '') & (pm.selector == 'greedyA_cost') & (pm.inference == 'fa')]
    if len(ca) and 'cost_total' in ca:
        # use per-model mean curves: for each budget fraction f interpolate mse at cost = f * cost_total
        fam = []
        gi = pm[(pm.group == '') & (pm.selector == 'greedyA') & (pm.inference == 'fa')]
        for fr in (0.10, 0.25, 0.50):
            dd = []
            for mdl, x in ca.groupby('model'):
                y = gi[gi.model == mdl]
                x = x.sort_values('cost'); y = y.sort_values('cost')
                B = fr * x.cost_total.mean()
                if B < x.cost.min() or B < y.cost.min() or B > x.cost.max() or B > y.cost.max(): continue
                dd.append(np.interp(B, x.cost, x.mse_std) - np.interp(B, y.cost, y.mse_std))
            if len(dd) > 5:
                m, ci, p = paired_boot(np.array(dd))
                fam.append(dict(family='F4', budget_frac=fr, diff_mse=m, lo=ci[0], hi=ci[1], p=p, n=len(dd)))
        if fam:
            f4 = pd.DataFrame(fam); f4['p_holm'] = holm(f4.p.values); out.append(f4)
else:
    # F3: group transfer
    fam = []
    for g in sorted(set(pm.group)):
        for k in (3, 8):
            a = pivot('greedyA', 'fa', k, g)
            for c in ['random', 'covered', 'central', 'pivqr', 'greedyA_blind']:
                b = pivot(c, 'fa', k, g)
                if len(b) == 0 or len(a) == 0: continue
                ix = a.index.intersection(b.index)
                m, ci, p = paired_boot((a[ix] - b[ix]).values)
                fam.append(dict(family='F3', group=g, k=k, comparator=c, diff_mse=m, lo=ci[0], hi=ci[1], p=p, n=len(ix), rel=m / b[ix].mean()))
    f3 = pd.DataFrame(fam); f3['p_holm'] = holm(f3.p.values); out.append(f3)
if out:
    pd.concat(out, ignore_index=True).to_csv(pref + '_families.csv', index=False)
    for o in out: print(o.round(4).to_string())

# ---------------------------------------------------------------- H1 and k-needed (standard mode)
if (pm.group == '').any():
    ref = C[(C.group == '') & (C.selector == 'all')]
    print(ref[['inference', 'k', 'rmse', 'rmse_lo', 'rmse_hi']].round(3).to_string())
    print(C[(C.group == '') & (C.selector == 'none')][['inference', 'k', 'rmse']].round(3).to_string())
    h = C[(C.group == '') & (C.selector == 'greedyA') & (C.inference == 'fa')][['k', 'rmse', 'pred_rmse_fa']].copy()
    h['rel_gap'] = (h.pred_rmse_fa - h.rmse).abs() / h.rmse
    h.to_csv(pref + '_h1_gap.csv', index=False); print(h.round(3).to_string())
    floor = ref[ref.inference == 'fa'].rmse.min()
    kn = []
    for (s, i), x in C[(C.group == '') & (~C.selector.isin(['all', 'none', 'oracle']))].groupby(['selector', 'inference']):
        x = x.sort_values('k')
        for tol in (0.05, 0.10, 0.20):
            ok = x[x.rmse <= (1 + tol) * floor]
            kn.append(dict(selector=s, inference=i, tol=tol, k_needed=int(ok.k.min()) if len(ok) else np.nan))
    pd.DataFrame(kn).to_csv(pref + '_kneeded.csv', index=False)
print('done')
