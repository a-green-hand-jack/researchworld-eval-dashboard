"""B_plaus (R6c): 90th percentile of observed per-task gains of fine-tune/base pairs (OLB contents, normalised points), by parent-size bucket.
Pooled over (pair, task) cells; each base weighted equally (weight 1/#cells of the base) so that a few bases supply few of the cells; CI by bootstrap over bases.
Also in sigma units (gain / board sigma of the task) for transfer to other boards.  Usage: analyze_bplaus.py OUTDIR"""
import sys, numpy as np, pandas as pd
out = sys.argv[1]
P = pd.read_csv("/hutian/repo/results/calibration_pairs.csv"); G = pd.read_csv("/hutian/repo/results/calibration_gains.csv")
gcols = [c for c in P.columns if c.startswith("gain_")]
sig = G[G.bucket == "all"].set_index("task").sigma_board
sigv = np.array([sig[c[5:]] if c[5:] in sig.index else np.nan for c in gcols])
rng = np.random.default_rng(20261129)

def wq(x, w, q):
    o = np.argsort(x); x, w = x[o], w[o]; c = np.cumsum(w) / w.sum()
    return x[np.searchsorted(c, q)]

def stat(sub, unit):
    X = sub[gcols].values / (sigv if unit == "sigma" else 1.0)
    w = np.repeat((1.0 / (X.shape[1] * sub.groupby("Base Model")["Base Model"].transform("size").values))[:, None], X.shape[1], 1)
    return wq(X.ravel(), w.ravel(), 0.9), wq(X.ravel(), np.ones(X.size), 0.9)

rows = []
for bk in ["all", "<3B", "3-10B", "10-30B", ">30B"]:
    sub = P if bk == "all" else P[P.bucket == bk]
    if len(sub) == 0: continue
    bases = sub["Base Model"].unique()
    for unit in ("points", "sigma"):
        bw, pooled = stat(sub, unit)
        bs = []
        for _ in range(500):
            pick = rng.choice(bases, len(bases))
            s2 = pd.concat([sub[sub["Base Model"] == b] for b in pick])
            bs.append(stat(s2, unit)[0])
        rows.append(dict(bucket=bk, unit=unit, n_pairs=len(sub), n_bases=len(bases), p90_base_weighted=bw, ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5), p90_pooled=pooled))
R = pd.DataFrame(rows); R.to_csv(f"{out}/calibration_bplaus.csv", index=False); print(R.round(2).to_string())
