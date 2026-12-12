"""Ceilings (claim F, exploratory): difference estimators whose predictor is fitted on the TARGET'S FULL ROW (oracle).
ability ceiling: p_ti = sigmoid(z_i + theta_t) (one-parameter Rasch-type, theta_t from the full row);
information ceiling: ridge-logistic on source-derived item features (z and the first 10 principal axes of the source matrix; 11 standardised features, no z_top) fitted on the full row.
Both are fixed before sampling, so the estimator is exactly design-unbiased; their RMSE is a floor for what a
source-derived predictor of the same family can reach. Evaluated on the primary's design and on SRS, same draws
(common random numbers) as the confirmatory run. Output: results/ceilings/<bench>_n<n>.npz"""
import sys, json, argparse, os, time
sys.path.insert(0, "src")
import numpy as np
from bpexp import data, core, configs
ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--n", type=int, default=50); ap.add_argument("--R", type=int, default=1000)
ap.add_argument("--split", default="extrapolation"); ap.add_argument("--out", default="results/ceilings")
a = ap.parse_args()
Y, models = data.load(a.bench)
S, T = data.split(Y, a.split)
sel = json.load(open("results/selected_n50.json"))[a.bench]
si = core.SourceInfo(Y[S]); Yt = Y[T]
dp = {k: sel["primary"][k] for k in ("H", "c", "gd") if k in sel["primary"]}
cfgs = {"random": dict(pred="none", H=1, c=1.0), "primary": sel["primary"],
        "ability_primary_design": dict(pred="oracle_ability", **dp), "info_primary_design": dict(pred="oracle_info", feat="z+f10", lam=1.0, **dp),
        "ability_srs": dict(pred="oracle_ability", H=1, c=1.0), "info_srs": dict(pred="oracle_info", feat="z+f10", lam=1.0, H=1, c=1.0)}
out = dict(models=np.array(models)[T], truth=Yt.mean(1))
for k, cfg in cfgs.items():
    t0 = time.time()
    r = configs.evaluate(si, Yt, cfg, a.n, a.R, (a.bench, "outer", a.n, a.split, 0))
    for f in ("rmse", "bias", "cov", "width"):
        out[f"{k}/{f}"] = r[f]
    out[f"{k}/cfg"] = json.dumps(cfg)
    print(a.bench, k, "meanRMSE=%.4f" % r["rmse"].mean(), "t=%.0fs" % (time.time() - t0), flush=True)
os.makedirs(a.out, exist_ok=True)
np.savez_compressed(f"{a.out}/{a.bench}_n{a.n}.npz", **out)
