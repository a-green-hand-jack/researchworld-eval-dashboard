#!/usr/bin/env python3
"""F1 (Brief rev. 12, exploratory, post hoc): matching-free H-regime test.

Open-LLM main (arc_challenge, bbh, ifeval, mmlu_pro), interpolation, per method BESTK, SADE, SRS_DIFF.  Over all existing cells
S in {10, 30, 58, 100, all} x k in {10, 20, 50, 100}, regress the log ESS ratio of each (benchmark, cell) (truncated at N/k, as in
the ESS ratio of the tidy files) on log S_eff and log k with a benchmark intercept (within-benchmark OLS, one row per
benchmark and cell, unweighted); S_eff = mean number of source models of the cell's partitions (the actual S: for S = all it is the
benchmark's source count).  Family bootstrap: the same multinomial family weights (group family universe, B replicates) for every
cell and benchmark, so the replicate of the regression resamples families jointly across cells; the CI is the percentile
interval of the replicates.  H-regime says the ESS ratio depends on S/k only: theta = beta_S + beta_k = 0 (beta_S = -beta_k).
Verdict: 'collapses' if the CI of theta lies within +-0.05; 'not distinguishable' if wider and containing 0; 'depends on S and k' otherwise.
Sensitivity: the same without the S = 10 cells.  Output: <out>/hregime_regression.csv  (params beta_S, beta_k, theta).
usage: hregime_regression.py --out results/tidy [--B 1000]
"""
import argparse, os, sys, glob
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggregate_adapt as AA
from bpred import analysis as A

BENCH = ["arc_challenge", "bbh", "ifeval", "mmlu_pro"]
SLEV = ["10", "30", "58", "100", "all"]
KS = [10, 20, 50, 100]
METH = ("BESTK", "SADE", "SRS_DIFF")


def ols(Y, lS, lk, bid, mask):
    """within-benchmark OLS of Y (n, B+1) on [lS, lk]; returns beta_S, beta_k (B+1,)."""
    sel = np.where(mask)[0]
    X = np.column_stack([lS[sel], lk[sel]]).astype(float)
    y = Y[sel]
    b = bid[sel]
    for u in np.unique(b):
        i = b == u
        X[i] -= X[i].mean(0)
        y[i] = y[i] - y[i].mean(0)
    beta = np.linalg.solve(X.T @ X, X.T @ y)
    return beta[0], beta[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=A.RAW)
    ap.add_argument("--raw_s58", default="/hutian/results_s58")
    ap.add_argument("--out", default="results/tidy")
    ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    cells = {}
    for b in BENCH:
        for S in SLEV:
            raw = a.raw_s58 if S == "58" else a.raw
            if glob.glob(os.path.join(raw, b, f"interp_S{S}_p*.npz")):
                cells[(b, S)] = A.Cells(b, "interp", S, raw=raw)
    fu = sorted({f for c in cells.values() for f in c.fams()})
    fi = {f: i for i, f in enumerate(fu)}
    C = A.fam_counts(fu, a.B, seed=AA.sd("openllm_main", "hreg_regression"))
    rows, keys, Seff = {}, [], {}
    for (b, S), cl in cells.items():
        W = A.weights_for(cl, fi, C)
        Seff[(b, S)] = float(np.mean([p["meta"]["n_src"] for p in cl.parts]))
        for k in KS:
            for m in METH:
                if f"{m}__k{k}" not in cl.parts[0]["z"]:
                    continue
                e = A.pooled_error_metrics(cl, m, k, W)
                rows[(b, S, k, m)] = np.log(np.minimum(e["ESS_RATIO"], cl.N / k))
    out = []
    bidx = {b: i for i, b in enumerate(BENCH)}
    for m in METH:
        ck = sorted([key for key in rows if key[3] == m], key=str)
        Y = np.array([rows[key] for key in ck])
        lS = np.log([Seff[(b, S)] for b, S, k, _ in ck])
        lk = np.log([k for b, S, k, _ in ck])
        bid = np.array([bidx[b] for b, S, k, _ in ck])
        for sens, mask in (("all_S", np.ones(len(ck), bool)), ("without_S10", np.array([S != "10" for b, S, k, _ in ck]))):
            bS, bk = ols(Y, lS, lk, bid, mask)
            for name, v in (("beta_S", bS), ("beta_k", bk), ("theta", bS + bk)):
                lo, hi = AA.ci(v)
                if name == "theta":
                    verdict = "collapses" if (lo >= -0.05 and hi <= 0.05) else ("not distinguishable" if lo < 0 < hi else "depends on S and k")
                else:
                    verdict = ""
                out.append(dict(status="final", method=m, sensitivity=sens, param=name, estimate=float(v[0]), ci_lo=lo, ci_hi=hi,
                                half_width=(hi - lo) / 2, verdict=verdict, n_rows=int(mask.sum()), n_benchmarks=len({b for b, *_ in np.array(ck, dtype=object)[mask]}),
                                n_families=len(fu), n_boot=v.shape[0] - 1, exploratory=1,
                                S_levels="/".join(sorted({S for b, S, k, _ in np.array(ck, dtype=object)[mask]}, key=lambda x: AA.sval(x))),
                                k_levels="/".join(map(str, KS))))
    os.makedirs(a.out, exist_ok=True)
    pd.DataFrame(out).to_csv(os.path.join(a.out, "hregime_regression.csv"), index=False)
    print(pd.DataFrame(out)[["method", "sensitivity", "param", "estimate", "ci_lo", "ci_hi", "verdict", "n_rows"]].round(3).to_string())


if __name__ == "__main__":
    main()
