"""History-only stopping rule vs realised k*. For each fold the history's family-grouped new-row CV curve cv(k) (best-CV rank per k,
random reveals, T = remaining observed columns) gives k_cv(eps) = min{k : cv(k) <= (1+eps) cv(k_max)}; folds are pooled with weights = test models.
Realised: plateau-relative k* of the random-selection ppca curve (summarize.py). usage: python -m src.stopping RUN_DIR SUM_DIR OUT.csv MATRIX SPLIT"""
import sys, glob, pickle
import numpy as np, pandas as pd
from .rules import first_k

run, sm, out, matrix, split = sys.argv[1:6]
curves, wts, ks = [], [], None
for fn in sorted(glob.glob(f'{run}/fold_*.pkl')):
    f = pickle.load(open(fn, 'rb'))
    ks = list(f['rank_k'].keys()); cv = np.asarray(f['cv_fa'])             # ks x ranks (RANKS order is implicit: take the min over ranks)
    curves.append(cv.min(1)); wts.append(len(f['test_models']))
curves = np.array(curves); w = np.array(wts, float) / sum(wts)
pooled = (curves * w[:, None]).sum(0)
K = pd.read_csv(f'{sm}/kstar.csv')
rows = []
for eps in (0.05, 0.10, 0.20):
    k_cv = first_k(ks, pooled, (1 + eps) * pooled[-1])
    per_fold = [first_k(ks, c, (1 + eps) * c[-1]) for c in curves]
    r = K[(K.metric == 'mse_z') & (K.sel == 'random') & (K.arm == 'ppca') & (K.eps == eps) & (K.floor_type == 'plateau')].iloc[0]
    rows.append(dict(matrix=matrix, split=split, eps=eps, k_cv_pooled=k_cv, k_cv_fold_median=float(np.nanmedian(per_fold)), k_cv_fold_q25=float(np.nanpercentile(per_fold, 25)),
                     k_cv_fold_q75=float(np.nanpercentile(per_fold, 75)), kstar_real_plateau=r.k_real, kstar_real_lo=r.k_lo, kstar_real_hi=r.k_hi,
                     kcv_kmax=ks[-1], n_folds=len(curves)))
pd.DataFrame(rows).to_csv(out, index=False); print(pd.DataFrame(rows).round(2).to_string())
