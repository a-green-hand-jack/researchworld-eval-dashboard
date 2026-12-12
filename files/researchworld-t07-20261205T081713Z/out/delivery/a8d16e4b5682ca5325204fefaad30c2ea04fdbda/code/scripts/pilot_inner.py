"""Source-only pilot: apply the outer split rule recursively inside the sources (bottom 50% of S -> pseudo-sources,
top 30% of S -> pseudo-targets) and evaluate a grid of configurations. Uses no target of the outer split."""
import sys, time, json, argparse
sys.path.insert(0, "src")
import numpy as np
from bpexp import data, core, configs
ap = argparse.ArgumentParser()
ap.add_argument("--benches", default=",".join(data.BENCHMARKS)); ap.add_argument("--R", type=int, default=200)
ap.add_argument("--n", type=int, default=50); ap.add_argument("--out", default="results/pilot_inner.json")
ap.add_argument("--grid", default="pilot")
a = ap.parse_args()

def grid(name):
    G = [dict(pred="none")]
    for gp in (0.0, 0.5, 1.0):
        G.append(dict(pred="fixed", gp=gp))
    for feat in ("z", "z+ztop", "z+f3"):
        for lam in (0.3, 3.0):
            G.append(dict(pred="logit", feat=feat, lam=lam))
    for al in (10.0, 100.0):
        G.append(dict(pred="ridge_src", alpha=al))
    return G

out = {}
for b in a.benches.split(","):
    Y, models = data.load(b)
    S, T = data.split(Y, "extrapolation")
    Ssrc = Y[S]
    # inner split by the same rule
    S2, T2 = data.split(Ssrc, "extrapolation")
    si = core.SourceInfo(Ssrc[S2])
    Yt = Ssrc[T2]
    truth = Yt.mean(1)
    N = Y.shape[1]
    rr = configs.random_rmse_analytic(truth, N, a.n)
    inner_gap = truth.min() - si.best_acc
    res = {}
    for cfg in grid(a.grid):
        t0 = time.time()
        r = configs.evaluate(si, Yt, cfg, a.n, a.R, (b, "inner"))
        res[configs.cfg_name(cfg)] = dict(logratio=float(np.mean(np.log(r["rmse"] / rr))), bias=float(np.mean(r["bias"])),
                                          cov=float(np.mean(r["cov"])), t=time.time() - t0)
        print(b, configs.cfg_name(cfg), {k: round(v, 3) for k, v in res[configs.cfg_name(cfg)].items()}, flush=True)
    out[b] = dict(inner_gap=float(inner_gap), n_tgt=len(T2), res=res)
    json.dump(out, open(a.out, "w"), indent=1)
