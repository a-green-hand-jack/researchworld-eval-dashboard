"""Outer evaluation of the selected configurations (+ fixed reference designs) on the real source/target split.
Per-target arrays are saved: results/outer/<bench>_<split>_n<n>.npz"""
import sys, json, argparse, os, time
sys.path.insert(0, "src")
import numpy as np
from bpexp import data, core, configs
ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--split", default="extrapolation")
ap.add_argument("--n", type=int, default=50); ap.add_argument("--R", type=int, default=1000)
ap.add_argument("--sel_n", type=int, default=50); ap.add_argument("--split_seed", type=int, default=0)
ap.add_argument("--out", default="results/outer")
ap.add_argument("--sel_split", default=None, help="split whose tuning selected the configurations (default: the evaluated split)")
ap.add_argument("--dedup", action="store_true", help="sensitivity: duplicated item columns removed from the estimand")
a = ap.parse_args()
Y, models = data.load(a.bench, a.dedup)
S, T = data.split(Y, a.split, a.split_seed)
ssp = a.sel_split or a.split
sel = json.load(open(f"results/selected_n{a.sel_n}{'' if ssp == 'extrapolation' else '_' + ssp}.json"))[a.bench]
si = core.SourceInfo(Y[S]); Yt = Y[T]; N = Y.shape[1]
cfgs = {"random": dict(pred="none", H=1, c=1.0), "primary": sel["primary"], "source_only": sel["source_only"],
        "uniform": sel["uniform"], "prop_strat": dict(pred="none", H=10, c=1.0)}
out = dict(models=np.array(models)[T], truth=Yt.mean(1), best_src=si.best_acc, sources=S, targets=T)
t0 = time.time()
for k, cfg in cfgs.items():
    r = configs.evaluate(si, Yt, cfg, a.n, a.R, (a.bench, "outer", a.n, a.split, a.split_seed))
    for f in ("rmse", "mae", "bias", "cov", "width", "est", "var"):
        out[f"{k}/{f}"] = r[f]
    out[f"{k}/cfg"] = json.dumps(cfg)
    print(a.bench, a.split, k, configs.cfg_name(cfg), "meanRMSE=%.4f" % r["rmse"].mean(), "t=%.0fs" % (time.time() - t0), flush=True)
os.makedirs(a.out, exist_ok=True)
np.savez_compressed(f"{a.out}/{a.bench}{'_dedup' if a.dedup else ''}_{a.split}{a.split_seed if a.split=='interpolation' else ''}_n{a.n}.npz", **out)
