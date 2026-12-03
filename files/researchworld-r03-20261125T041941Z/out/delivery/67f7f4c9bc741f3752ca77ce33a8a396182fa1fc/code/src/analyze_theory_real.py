"""Real-board overlay (Fig 4d): the factor model's own predicted error (pv, from the history-only fit, summed over the unrevealed
benchmarks) vs the realised error on held-out rows, pooled over test rows, per (board, split, selector, k); imputer fa.
ratio = realised / predicted (1 = calibrated; > 1 = the formula is over-confident).  CI: family-cluster bootstrap of the realised
error and of the ratio.   Output results/tables/theory_real.csv.   python3 src/analyze_theory_real.py [--B 1000]"""
import argparse, glob, os
import numpy as np, pandas as pd
ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=1000); a = ap.parse_args()
rows = []
for p in sorted(glob.glob("results/raw/*__z.records.parquet")):
    b = os.path.basename(p).split("__")
    board, split = b[0], b[1]
    d = pd.read_parquet(p, columns=["fold", "row", "fam", "sel", "imp", "k", "sse", "nt", "pv", "draw"])
    d = d[(d.imp == "fa") & d.sel.isin(["Aout", "random", "D", "practitioner"]) & d.pv.notna()]
    d = d.groupby(["row", "fam", "sel", "k"], as_index=False)[["sse", "nt", "pv"]].mean()
    fams = np.array(sorted(d.fam.unique())); F = len(fams); fi = {f: i for i, f in enumerate(fams)}
    rng = np.random.default_rng(0)
    W = np.stack([np.bincount(rng.integers(0, F, F), minlength=F) for _ in range(a.B)]).astype(float)
    d["fi"] = d.fam.map(fi)
    for (sel, k), g in d.groupby(["sel", "k"]):
        s = g.groupby("fi")[["sse", "nt", "pv"]].sum()
        v = {c: np.zeros(F) for c in ("sse", "nt", "pv")}
        for c in v:
            v[c][s.index.values] = s[c].values
        real, pred = v["sse"].sum() / v["nt"].sum(), v["pv"].sum() / v["nt"].sum()
        br = (W @ v["sse"]) / (W @ v["nt"]); bratio = (W @ v["sse"]) / (W @ v["pv"])
        rows.append(dict(board=board, split=split, sel=sel, k=k, predicted=pred, realised=real, ci_lo=np.percentile(br, 2.5), ci_hi=np.percentile(br, 97.5),
                         ratio=real / pred, ratio_lo=np.percentile(bratio, 2.5), ratio_hi=np.percentile(bratio, 97.5), n_units=len(g), n_families=F))
pd.DataFrame(rows).to_csv("results/tables/theory_real.csv", index=False)
print(len(rows))
