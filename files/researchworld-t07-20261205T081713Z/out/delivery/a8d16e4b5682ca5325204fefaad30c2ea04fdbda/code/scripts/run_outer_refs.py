"""Reference methods on the outer split with the same draws as run_outer.py (common random numbers): our re-implementation of
the starter AIPW (ridge on source outcomes, alpha 10, uniform design), Rasch-type (one-feature logistic, uniform design),
difficulty shift (source-only p, uniform design), proportional stratified with a post-stratified (source-only) difference
estimator, and the same without predictor is `prop_strat` of run_outer.py. Default hyper-parameters, NOT tuned (tuned_by=default).
Output results/outer_refs/<bench>_<split>_n<n>.npz"""
import sys, json, argparse, os, time
sys.path.insert(0, "src")
import numpy as np
from bpexp import data, core, configs
ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--split", default="extrapolation")
ap.add_argument("--n", type=int, default=50); ap.add_argument("--R", type=int, default=1000)
ap.add_argument("--split_seed", type=int, default=0); ap.add_argument("--out", default="results/outer_refs")
a = ap.parse_args()
Y, models = data.load(a.bench)
S, T = data.split(Y, a.split, a.split_seed)
si = core.SourceInfo(Y[S]); Yt = Y[T]
cfgs = {"aipw_pub": dict(pred="ridge_src", alpha=10.0, H=1, c=1.0),
        "rasch": dict(pred="logit", feat="z", lam=3.0, H=1, c=1.0),
        "diff_shift": dict(pred="fixed", gp=1.0, H=1, c=1.0),
        "prop_strat_post": dict(pred="fixed", gp=0.0, H=10, c=1.0)}
out = dict(models=np.array(models)[T], truth=Yt.mean(1), best_src=si.best_acc)
for k, cfg in cfgs.items():
    t0 = time.time()
    r = configs.evaluate(si, Yt, cfg, a.n, a.R, (a.bench, "outer", a.n, a.split, a.split_seed))
    for f in ("rmse", "mae", "bias", "cov", "width", "est", "var"):
        out[f"{k}/{f}"] = r[f]
    out[f"{k}/cfg"] = json.dumps(cfg)
    print(a.bench, k, "meanRMSE=%.4f" % r["rmse"].mean(), "t=%.0fs" % (time.time() - t0), flush=True)
os.makedirs(a.out, exist_ok=True)
np.savez_compressed(f"{a.out}/{a.bench}_{a.split}{a.split_seed if a.split=='interpolation' else ''}_n{a.n}.npz", **out)
