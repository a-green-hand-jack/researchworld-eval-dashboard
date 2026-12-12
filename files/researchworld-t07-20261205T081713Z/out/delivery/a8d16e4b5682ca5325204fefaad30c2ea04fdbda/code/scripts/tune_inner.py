"""Pseudo-frontier tuning for ONE benchmark, sources only: the outer split rule applied inside the sources
(bottom 50% of S pseudo-sources, top 30% of S pseudo-targets). Evaluates the whole pre-specified grid and stores
the criterion mean_t log(RMSE_config / RMSE_random,exact) per configuration. No outer target is touched."""
import sys, time, json, argparse, os
sys.path.insert(0, "src")
import numpy as np
from bpexp import data, core, configs
ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--R", type=int, default=200)
ap.add_argument("--n", type=int, default=50); ap.add_argument("--out", default="results/inner")
ap.add_argument("--split", default="extrapolation", help="outer split rule; the same rule is applied inside the sources (exploratory variants: extrap_c30, extrap_c70, interpolation)")
ap.add_argument("--dedup", action="store_true")
a = ap.parse_args()
TAG = "" if a.split == "extrapolation" else "_" + a.split
Y, models = data.load(a.bench)
S, T = data.split(Y, a.split)
Ssrc = Y[S]
S2, T2 = data.split(Ssrc, a.split)
si = core.SourceInfo(Ssrc[S2]); Yt = Ssrc[T2]; truth = Yt.mean(1); N = Y.shape[1]
rr = configs.random_rmse_analytic(truth, N, a.n)
rows = []
t00 = time.time()
for cfg in configs.grid():
    t0 = time.time()
    r = configs.evaluate(si, Yt, cfg, a.n, a.R, (a.bench, "inner", a.n) + (() if not TAG else (a.split,)))
    rows.append(dict(cfg=cfg, name=configs.cfg_name(cfg), crit=float(np.mean(np.log(r["rmse"] / rr))),
                     crit_t=np.log(r["rmse"] / rr).tolist(), bias=float(np.mean(r["bias"])), cov=float(np.mean(r["cov"])),
                     t=time.time() - t0))
    print(a.bench, rows[-1]["name"], round(rows[-1]["crit"], 4), round(rows[-1]["t"], 1), flush=True)
os.makedirs(a.out, exist_ok=True)
json.dump(dict(bench=a.bench, n=a.n, R=a.R, n_pseudo_targets=len(T2), n_pseudo_sources=len(S2),
               inner_gap_acc=float(truth.min() - Ssrc[S2].mean(1).max()), inner_target_range=[float(truth.min()), float(truth.max())],
               rows=rows, total_time=time.time() - t00), open(f"{a.out}/{a.bench}{TAG}_n{a.n}.json", "w"))
