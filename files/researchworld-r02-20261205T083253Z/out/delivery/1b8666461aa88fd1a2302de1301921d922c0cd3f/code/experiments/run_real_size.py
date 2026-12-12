"""C2 on real data: region sizes (3 measures) for the conformal methods, repeated splits, subsample of test items per split.
usage: python code/experiments/run_real_size.py DATASET OUT.parquet [--R 20] [--npts 100] [--N 40000]"""
import argparse, sys, os, json, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src")); sys.path.insert(0, os.path.dirname(__file__))
from run_real import load
from cpc.methods import default_methods
from cpc.volume import region_sizes
ap = argparse.ArgumentParser(); ap.add_argument("dataset"); ap.add_argument("out"); ap.add_argument("--R", type=int, default=20); ap.add_argument("--npts", type=int, default=100)
ap.add_argument("--N", type=int, default=40000); ap.add_argument("--alpha", type=float, default=0.1); ap.add_argument("--eps", type=float, default=1e-3); ap.add_argument("--eps_ait", type=float, default=1e-3)
a = ap.parse_args(); P, H, sp = load(a.dataset); n = len(P); rows = []; t0 = time.time()
for r in range(a.R):
    rng = np.random.default_rng(np.random.SeedSequence([11, r])); perm = rng.permutation(n)
    ifit, ical, ite = perm[:sp["n_fit"]], perm[sp["n_fit"]:sp["n_fit"] + sp["n_cal"]], perm[sp["n_fit"] + sp["n_cal"]:]
    ms = [m for m in default_methods(a.eps) if m.conformal]
    for m in ms: m.fit(P[ifit], H[ifit]); m.calibrate(P[ical], H[ical], a.alpha)
    for i in rng.choice(ite, a.npts, replace=False):
        out = region_sizes(ms, P[i], rng, N=a.N, mu_true=None, eps_ait=a.eps_ait)
        for mn, v in out.items(): rows.append(dict(rep=r, item=int(i), method=mn, min_yhat=float(P[i].min()), **v))
pd.DataFrame(rows).to_parquet(a.out); json.dump(dict(vars(a), n=n, **sp, seconds=time.time() - t0), open(a.out.replace(".parquet", "_cfg.json"), "w")); print("done", time.time() - t0)
