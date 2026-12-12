"""Real-matrix error against the law's exact prediction, one row per matrix x split x selection x k -> results/law_ratio.csv.
Derived from curve.csv (inference ppca, units z, target random20) and law_pred.csv (E_pred_exact_<selection>, F = in-sample floor).
The prediction has no interval (it is a plug-in from the in-sample fit), so ratio_lo/hi only carry the family-bootstrap interval of the measured E.
usage: python -m src.export_law_ratio results"""
import sys, os, pandas as pd
out = sys.argv[1]
c = pd.read_csv(os.path.join(out, 'curve.csv')); l = pd.read_csv(os.path.join(out, 'law_pred.csv'))
c = c[(c.inference == 'ppca') & (c.units == 'z') & (c.target_set == 'random20') & c.selection.isin(['random', 'greedyA'])]
rows = []
for sel in ['random', 'greedyA']:
    m = c[c.selection == sel].merge(l[l.target_set == 'random20'], on=['matrix', 'split', 'metric', 'k'], how='inner', validate='one_to_one')
    p = m['E_pred_exact_' + sel]
    rows.append(pd.DataFrame(dict(matrix=m.matrix, split=m.split, selection=sel, metric=m.metric, k=m.k, E_real=m.err_mean, E_real_lo=m.ci_lo, E_real_hi=m.ci_hi,
        E_pred_exact=p, ratio=m.err_mean / p, ratio_lo=m.ci_lo / p, ratio_hi=m.ci_hi / p, F_hist=m.F, E_over_F=m.err_mean / m.F, n_families=m.n_families)))
r = pd.concat(rows); r = r[r.k.isin([1, 3, 10, 24, 40])].sort_values(['matrix', 'split', 'metric', 'selection', 'k'])
print('rows', len(r), 'matrices', r.matrix.nunique()); r.to_csv(os.path.join(out, 'law_ratio.csv'), index=False)
