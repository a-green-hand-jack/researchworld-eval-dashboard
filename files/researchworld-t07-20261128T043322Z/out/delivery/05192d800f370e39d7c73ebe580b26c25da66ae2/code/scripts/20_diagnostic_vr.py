"""A-priori diagnostic (source data only). For each (benchmark, split) compute, from the SOURCE models of that split,
the predicted RMSE ratio of the difference estimator (low-rank f) to the random mean:
    r(n) = sqrt( mean_v var_j(y_vj - f_vj) / mean_v var_j(y_vj) ),
where validation models v are held-out sources, f is the item model fitted on the remaining sources with v's ability fitted on an
SRS of n items (5 subsets per v). Two inner fold types: 'iid' (random 20% of sources) and 'matched' (the split's shift type:
frontier -> top-20% sources; family -> largest source family; iid -> same as iid). Also source-accuracy spread (baseline predictor).
usage: 20_diagnostic_vr.py <benchmark> <out csv>"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src import data, splits
from src.lowrank import LowRank
from src.runner import seed_of

bench, out = sys.argv[1], sys.argv[2]
Y, names = data.load(bench)
sps, fams = splits.make_splits(bench, Y, names)
cfg = __import__("json").load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prespec.json")))
rows = []
for sp in sps:
    S = Y[sp["src"]].astype(np.float64)
    M, N = S.shape
    acc = S.mean(1)
    rng = np.random.default_rng(seed_of(bench, sp["split_id"], "diag"))
    folds = {}
    perm = rng.permutation(M)
    nv = max(2, int(round(0.2 * M)))
    folds["iid"] = perm[:nv]
    if sp["regime"] == "frontier":
        folds["matched"] = np.argsort(acc)[-nv:]
    elif sp["regime"] == "family" and fams is not None:
        fa = np.array(fams)[sp["src"]]
        u, c = np.unique(fa, return_counts=True)
        f = u[np.argmax(c)]
        folds["matched"] = np.where(fa == f)[0]
    else:
        folds["matched"] = folds["iid"]
    for kind, va in folds.items():
        tr = np.setdiff1d(np.arange(M), va)
        lr = LowRank(cfg["d"], cfg["lam_lr"], cfg["steps"], seed=seed_of(bench, sp["split_id"], kind)).fit(S[tr])
        for n in cfg["n_grid"]:
            if n > max(10, N // 4) or n not in (50, 200):
                continue
            ve, vy = [], []
            for rep in range(5):
                I = rng.choice(N, n, replace=False)
                W = lr.fit_targets(I, S[va][:, I])
                F = lr.predict_all(W).astype(np.float64)
                ve.append(((S[va] - F) - (S[va] - F).mean(1, keepdims=True)) ** 2)
                vy.append((S[va] - S[va].mean(1, keepdims=True)) ** 2)
            r = np.sqrt(np.mean(ve) / np.mean(vy))
            rows.append(dict(bench=bench, regime=sp["regime"], split_id=sp["split_id"], inner=kind, n=n, vr_ratio=r,
                             n_val=len(va), src_acc_sd=acc.std(), src_acc_mean=acc.mean()))
    print(bench, sp["split_id"], flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
