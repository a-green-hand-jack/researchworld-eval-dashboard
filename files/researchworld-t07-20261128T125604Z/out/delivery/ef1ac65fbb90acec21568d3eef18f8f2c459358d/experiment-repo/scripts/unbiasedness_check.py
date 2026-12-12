"""Large-R design-unbiasedness check for the source-only designs with the plain (HT / mean) and src-diff estimators.
For each (design, estimator) and a target set, report mean z and mean z^2 of bias over R draws (z^2 ~ 1 for an exactly unbiased estimator
under independent targets; targets share draws, so mean z is a single correlated realisation).  Also E[sum of weights].
usage: python scripts/unbiasedness_check.py --bench mmlu --R 5000 --ks 25,100 --out results/unbiasedness_check.csv
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from data import load_bench, make_splits
import methods as M

ap = argparse.ArgumentParser()
ap.add_argument("--bench", nargs="+", default=["mmlu"]); ap.add_argument("--R", type=int, default=5000)
ap.add_argument("--ks", default="25,100"); ap.add_argument("--out", default="results/unbiasedness_check.csv")
a = ap.parse_args()
rows = []
for b in a.bench:
    Y, names, info = load_bench(b)
    sp = [s for s in make_splits(b, Y, names) if s["split"] == "random" and s["fold"] == 0][0]
    Ys, Yt = Y[sp["src"]], Y[sp["tgt"]]
    T, n = Yt.shape; acc = Yt.mean(1)
    si = M.SourceInfo(Ys, seed=0, fit_irt=False)
    lab = {"diff": si.strata_diff, "clus": si.strata_cluster()}
    pr = M.PredSrc(si)
    for k in [int(x) for x in a.ks.split(",")]:
        est = {}; wsum = {}
        for r in range(a.R):
            g = np.random.default_rng((12345, r)); U = g.random(n); U2 = g.random()
            des = {"srs": M.design_srs(n, k, U), "strat": M.design_strat(si, k, U, lab["diff"], "prop"),
                   "ney": M.design_strat(si, k, U, lab["diff"], "ney", 0.5), "clus": M.design_strat(si, k, U, lab["clus"], "prop"),
                   "pps": M.design_pps(si, k, U, U2, "s", 0.5)}
            for dn, (idx, w) in des.items():
                Yc = Yt[:, idx].astype(float)
                est.setdefault((dn, "plain"), []).append(Yc @ w)
                st = pr.fit(idx, Yc); d, _ = M.est_diff_and_mb(pr, st, Yc, idx, w, n)
                est.setdefault((dn, "src-diff"), []).append(d)
                wsum.setdefault(dn, []).append(w.sum())
        for (dn, en), v in est.items():
            e = np.array(v) - acc[None]; bias = e.mean(0); sd = e.std(0, ddof=1)
            z = bias / (sd / np.sqrt(a.R))
            rows.append(dict(bench=b, k=k, design=dn, est=en, R=a.R, mean_bias=bias.mean(), max_abs_bias=np.abs(bias).max(), mean_z=z.mean(), mean_z2=(z ** 2).mean(),
                             mean_wsum=np.mean(wsum[dn]), n_targets=T))
        print(b, k, "done", flush=True)
df = pd.DataFrame(rows); os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True); df.to_csv(a.out, index=False)
print(df.round(4).to_string(index=False))
