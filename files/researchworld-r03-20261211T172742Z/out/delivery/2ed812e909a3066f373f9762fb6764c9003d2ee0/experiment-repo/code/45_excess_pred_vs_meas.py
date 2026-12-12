"""Predicted (T1) vs measured excess over the floor of S6+P5, in raw points, at each k, with intervals (PREREG Addendum 2 claim (iii); requested by story-repo, experiment-repo#9 item 3).
Same per-model quantities as the `ct_excess_curve_*` files of 24_aggregate_ct.py (fixed k_max subset): e = RMSE(S6+P5) - RMSE(floor) on T, p = T1 predicted excess, both averaged over the model's eligible splits.
Per k: mean e, mean p, the paired difference d = p - e; 90% group-bootstrap intervals (B = 5000, resampling unit = held-out group, as everywhere) on each; and, for G, the intervals over the 10 outer folds
(per-fold mean of the same per-model values; t-interval, 9 df, on the 10 fold means; the groups are disjoint across folds). S and T are one outer fold: group bootstrap only.
usage: python 45_excess_pred_vs_meas.py <data_dir> <ct_dir> <out_csv> <label> [k_cap]"""
import os, sys, glob, numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.dirname(__file__))
from common import *
B = 5000
data_dir, ctdir, out_csv, label = sys.argv[1:5]
Y, mods, tasks, et = load_matrix(data_dir); org = mods.org.values; N = Y.shape[1]

def boot(vals, groups, seed):
    ug, inv = np.unique(groups, return_inverse=True); rng = np.random.default_rng(seed)
    dr = rng.integers(0, len(ug), size=(B, len(ug)))
    gs = np.bincount(inv, weights=vals, minlength=len(ug)); gn = np.bincount(inv, minlength=len(ug)).astype(float)
    reps = gs[dr].sum(1) / gn[dr].sum(1)
    return vals.mean(), np.percentile(reps, 5), np.percentile(reps, 95)

d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(ctdir, "*_ct.parquet")))], ignore_index=True)
splits = make_splits(mods); rows = []
fold_of = {s: {m: f for f, _, te in splits[s] for m in te} for s in ("G", "T")}
a, tr, te = strength_split(Y); fold_of["S"] = {m: 0 for m in te}
for s in sorted(d.split.unique()):
    if s not in fold_of: continue
    ds = d[d.split == s]; ks = sorted(K_GRID); kmax = max(ks)
    fixed = set(ds[(ds.rule == "floor") & (ds.k == kmax)].model)
    for k in ks:
        F = ds[(ds.rule == "floor") & (ds.k == k)].set_index("model"); g = ds[(ds.rule == "S6") & (ds.inf == "P5") & (ds.k == k)].set_index("model")
        idx = [m for m in g.index.intersection(F.index) if m in fixed]
        if len(idx) < 5: continue
        idx = np.array(idx); gg = org[idx]
        e = g.loc[idx, "rmse"].values - F.loc[idx, "rmse"].values
        p = np.sqrt(g.loc[idx, "t1_mse"].values) - np.sqrt(F.loc[idx, "t1_floor_mse"].values)
        r = dict(matrix=label, split=s, k=k, n_models=len(idx), n_groups=len(set(gg)), floor=float(F.loc[idx, "rmse"].mean()))
        for nme, v, sd in (("meas", e, 1), ("pred", p, 2), ("diff", p - e, 3)):
            m, lo, hi = boot(v, gg, 7000 * sd + k); r.update({nme: m, nme + "_lo90": lo, nme + "_hi90": hi})
        fo = np.array([fold_of[s][m] for m in idx]); fl = sorted(set(fo)); r["n_folds"] = len(fl)
        if len(fl) >= 5:
            for nme, v in (("meas", e), ("pred", p), ("diff", p - e)):
                fm = np.array([v[fo == f].mean() for f in fl]); h = stats.t.ppf(0.95, len(fl) - 1) * fm.std(ddof=1) / np.sqrt(len(fl))
                r.update({nme + "_fold_mean": fm.mean(), nme + "_fold_lo90": fm.mean() - h, nme + "_fold_hi90": fm.mean() + h})
        rows.append(r)
pd.DataFrame(rows).to_csv(out_csv, index=False)
print(pd.DataFrame(rows)[["split", "k", "n_models", "floor", "meas", "meas_lo90", "meas_hi90", "pred", "pred_lo90", "pred_hi90", "diff", "diff_lo90", "diff_hi90"]].round(2).to_string())
