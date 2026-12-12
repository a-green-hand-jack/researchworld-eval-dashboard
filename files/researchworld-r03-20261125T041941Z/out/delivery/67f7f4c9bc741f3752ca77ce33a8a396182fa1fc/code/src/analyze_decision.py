"""Decision-oriented and per-benchmark metrics from the saved predictions (results/raw/*.preds.npz).

For each (board, split, selector, imputer, k) and each benchmark j that was NOT revealed for a test row:
  spearman_j   rank correlation of prediction and truth across the test rows where j was unrevealed
  recall_j     share of the true top-10% (by truth) that is also in the predicted top-10%
  macro_skill  mean over benchmarks of 1 - SSE_j / SSE0_j  (SSE0 = history-mean predictor)
Each is averaged over benchmarks with >= MINROWS unrevealed rows (benchmarks weighted equally).
CIs: family-cluster bootstrap (families resampled; ranks / top sets are kept from the full sample and the bootstrap
weights enter the correlation and the recall; a standard weighted approximation, documented in REPRODUCE.md).
Random selector: the saved predictions are draw 0 only.
"""
import argparse, glob, os
import numpy as np, pandas as pd
from scipy.stats import rankdata

MINROWS = 12
OUT = "results/tables"


def wcorr(W, a, b):
    """weighted Pearson of a,b under B weight vectors (B x n) -> B"""
    sw = W.sum(1)
    ma, mb = (W @ a) / sw, (W @ b) / sw
    da, db = a[None] - ma[:, None], b[None] - mb[:, None]
    cov = (W * da * db).sum(1) / sw
    va, vb = (W * da * da).sum(1) / sw, (W * db * db).sum(1) / sw
    return cov / np.sqrt(va * vb + 1e-300)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--B", type=int, default=300)
    ap.add_argument("--glob", default="results/raw/*.preds.npz")
    ap.add_argument("--imps", default="fa,ens,kernel")
    a = ap.parse_args()
    imps = a.imps.split(",")
    rows_out = []
    for path in sorted(glob.glob(a.glob)):
        base = os.path.basename(path).replace(".preds.npz", "")
        board, split = base.split("__")[:2]
        z = np.load(path, allow_pickle=True)
        recs = pd.read_parquet(path.replace(".preds.npz", ".records.parquet"), columns=["row", "fam"]).drop_duplicates("row")
        fam_of = dict(zip(recs.row, recs.fam))
        rows = z["rows"]
        fam = np.array([fam_of[r] for r in rows])
        ufam, fidx = np.unique(fam, return_inverse=True)
        truth = z["truth"].astype(float)
        n, N = truth.shape
        rng = np.random.default_rng(0)
        cnt = np.zeros((a.B, len(ufam)))
        for b in range(a.B):
            cnt[b] = np.bincount(rng.integers(0, len(ufam), len(ufam)), minlength=len(ufam))
        Wrow = cnt[:, fidx]                                   # B x n row weights
        keys = [k.split("|") for k in z.files if k not in ("rows", "truth")]
        sels = sorted({k[0] for k in keys if k[1] != "S"})
        ks = sorted({int(k[2]) for k in keys})
        for sel in sels:
            for k in ks:
                skey = f"{sel}|S|{k}"
                if skey not in z.files:
                    continue
                S = z[skey]
                mean_key = next((f"{sel}|mean|{k}" for _ in [0] if f"{sel}|mean|{k}" in z.files), None)
                if mean_key is None:
                    continue
                Pm = z[mean_key].astype(float)
                for imp in imps:
                    key = f"{sel}|{imp}|{k}"
                    if key not in z.files:
                        continue
                    P = z[key].astype(float)
                    sp = np.full((a.B + 1, N), np.nan); rc = np.full((a.B + 1, N), np.nan); ms = np.full((a.B + 1, N), np.nan)
                    for j in range(N):
                        u = ~S[:, j]
                        if u.sum() < MINROWS:
                            continue
                        t, p, p0 = truth[u, j], P[u, j], Pm[u, j]
                        w = Wrow[:, u]
                        w1 = np.ones((1, u.sum()))
                        ww = np.vstack([w1, w])
                        rt, rp = rankdata(t), rankdata(p)
                        sp[:, j] = wcorr(ww, rt, rp)
                        m = max(1, int(round(0.1 * u.sum())))
                        top_t = rt > u.sum() - m
                        top_p = rp > u.sum() - m
                        hit = (top_t & top_p).astype(float)
                        rc[:, j] = (ww @ hit) / np.maximum(ww @ top_t.astype(float), 1e-9)
                        ms[:, j] = 1 - (ww @ (t - p) ** 2) / (ww @ (t - p0) ** 2 + 1e-300)
                    row = dict(board=board, split=split, sel=sel, imp=imp, k=k, n_rows=n, n_fam=len(ufam),
                               n_bench=int(np.isfinite(sp[0]).sum()))
                    for name, arr in (("spearman", sp), ("recall10", rc), ("macro_skill", ms)):
                        v = np.nanmean(arr, axis=1)
                        row[name] = v[0]
                        row[name + "_lo"], row[name + "_hi"] = np.nanpercentile(v[1:], [2.5, 97.5])
                    rows_out.append(row)
    d = pd.DataFrame(rows_out)
    os.makedirs(OUT, exist_ok=True)
    d.to_csv(f"{OUT}/decision.csv", index=False)
    print(len(d))


if __name__ == "__main__":
    main()
