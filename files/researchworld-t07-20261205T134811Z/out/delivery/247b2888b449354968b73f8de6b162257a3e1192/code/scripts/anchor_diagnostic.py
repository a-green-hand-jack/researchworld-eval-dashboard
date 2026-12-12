"""Why the re-implemented Anchor Points (anchor/mean, n = 100, random regime) fails the sanity check on gpqa and musr (Brief rev 10, request 4).
Per development benchmark, 5 random-regime folds x 3 seeds: (a) the shipped design (k-means on the 16 principal coordinates of the source columns, 1 start, 25 iterations),
(b) the same with a converged k-means (5 starts, 300 iterations), (c) converged k-means on the raw source-correctness vectors of the items (the embedding of the original method).
Reports the log MAE ratio against a random sample of 100 items (plain mean) on the same targets, the effective number of anchors 1 / sum(w^2), the largest cluster weight and the
bias of the weighted mean (mean over targets of estimate - truth). Writes results/anchor_diagnostic.csv. python code/scripts/anchor_diagnostic.py [--out results/anchor_diagnostic.csv]"""
import argparse, os, sys
import numpy as np, pandas as pd
from sklearn.cluster import KMeans
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems.data import load_bench, make_splits, DEV

ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results/anchor_diagnostic.csv"); ap.add_argument("--root", default="data/raw")
a = ap.parse_args()


def anchors(Z, n, seed, n_init, max_iter):
    km = KMeans(n_clusters=n, n_init=n_init, max_iter=max_iter, random_state=seed).fit(Z); lab = km.labels_; idx, w = [], []
    for c in range(n):
        mem = np.where(lab == c)[0]
        if len(mem) == 0:
            continue
        dd = ((Z[mem] - km.cluster_centers_[c]) ** 2).sum(1); idx.append(mem[np.argmin(dd)]); w.append(len(mem))
    w = np.array(w, float)
    return np.array(idx), w / w.sum(), n - len(w)


rows = []
for b in DEV:
    X, names, _ = load_bench(b, a.root); N = X.shape[1]
    for sp in make_splits(X, names, regimes=("R",)):
        Xs, Xt = X[sp.src], X[sp.tgt]; yt = Xt.mean(1)
        Z = Xs.astype(np.float32) - Xs.mean(0, keepdims=True).astype(np.float32)
        U, S, Vt = np.linalg.svd(Z, full_matrices=False); Zi = (Vt[:16].T * S[:16]).astype(np.float32); raw = Xs.T.astype(np.float32)
        p = Xs.mean(0)
        for seed in range(3):
            rnd = np.random.default_rng(1000 * sp.sid + seed).choice(N, 100, replace=False); mr = np.abs(Xt[:, rnd].mean(1) - yt).mean()
            for name, Zv, ni, mi in [("shipped (pc16, 1 start, 25 it)", Zi, 1, 25), ("converged (pc16, 5 starts, 300 it)", Zi, 5, 300), ("converged, raw item vectors", raw, 5, 300)]:
                idx, w, empty = anchors(Zv, 100, seed, ni, mi); e = Xt[:, idx] @ w - yt
                rows.append(dict(benchmark=b, split=sp.sid, seed=seed, variant=name, mae=float(np.abs(e).mean()), mae_random_mean=float(mr), n_eff_anchors=float(1 / (w ** 2).sum()),
                                 max_cluster_weight=float(w.max()), empty_clusters=int(empty), bias=float(e.mean()), near_constant_item_share=float(((p < 0.02) | (p > 0.98)).mean())))
d = pd.DataFrame(rows)
g = d.groupby(["benchmark", "variant"]).agg(mae=("mae", "mean"), mae_random_mean=("mae_random_mean", "mean"), n_eff_anchors=("n_eff_anchors", "mean"), max_cluster_weight=("max_cluster_weight", "mean"),
                                           empty_clusters=("empty_clusters", "sum"), bias=("bias", "mean"), near_constant_item_share=("near_constant_item_share", "mean"), n_runs=("seed", "size")).reset_index()
g["log_ratio_vs_random_mean"] = np.log(g.mae / g.mae_random_mean)
assert g.n_runs.eq(15).all() and g.notna().all().all()
g.to_csv(a.out, index=False); print(g.round(4).to_string())
