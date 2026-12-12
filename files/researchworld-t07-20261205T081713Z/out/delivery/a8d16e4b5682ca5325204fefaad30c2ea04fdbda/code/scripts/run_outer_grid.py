"""EVALUATION ONLY (exploratory, claim C): the whole pre-specified grid on the outer split, R draws.
Nothing from this file feeds any selection."""
import sys, json, argparse, os, time
sys.path.insert(0, "src")
import numpy as np
from bpexp import data, core, configs
ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--n", type=int, default=50)
ap.add_argument("--R", type=int, default=300); ap.add_argument("--out", default="results/outer_grid")
a = ap.parse_args()
Y, models = data.load(a.bench)
S, T = data.split(Y, "extrapolation")
si = core.SourceInfo(Y[S]); Yt = Y[T]; N = Y.shape[1]; truth = Yt.mean(1)
rr = configs.random_rmse_analytic(truth, N, a.n)
rows = []
for cfg in configs.grid():
    r = configs.evaluate(si, Yt, cfg, a.n, a.R, (a.bench, "outer_grid", a.n))
    rows.append(dict(cfg=cfg, name=configs.cfg_name(cfg), crit=float(np.mean(np.log(r["rmse"] / rr))), crit_t=np.log(r["rmse"] / rr).tolist(),
                     bias=float(np.mean(r["bias"])), cov=float(np.mean(r["cov"]))))
    print(a.bench, rows[-1]["name"], round(rows[-1]["crit"], 4), flush=True)
os.makedirs(a.out, exist_ok=True)
json.dump(dict(bench=a.bench, n=a.n, R=a.R, rows=rows), open(f"{a.out}/{a.bench}_n{a.n}.json", "w"))
