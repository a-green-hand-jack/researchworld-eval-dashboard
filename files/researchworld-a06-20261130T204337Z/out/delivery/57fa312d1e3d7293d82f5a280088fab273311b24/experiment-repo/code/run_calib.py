"""C0: device calibration.  Same analysis code run (a) with fresh search sets from a known-truth synthetic
superpopulation (known_truth) and (b) as replay on finite pools of P items drawn from that model, truth =
accuracy on pool minus S (replay; also with the truth variance removed, replay_ntv).
usage: run_calib.py MODEL OUT.csv [REPS] [PROCS]   MODEL = 'generic' | path to fitted model npz."""
import sys, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from synth import *

NS = [30, 100, 300]
KS = [5, 20, 40]
SEARCHES = ["random", "sh"]
METH = ["R0", "R3", "R4cf"]
P_POOL, N_POOLS = 1600, 8


def load_model(spec):
    if spec == "generic":
        return make_pool_model(40, 0.32, 0.03, b=1.5, w=0.5, rng=np.random.default_rng(5))
    d = np.load(spec)
    return Model(d["a"], d["b"], float(d["w"]), d["z_support"])


def cell(args):
    spec, n, K, search, seed, reps = args
    rng = np.random.default_rng(np.random.SeedSequence([seed, n, K, SEARCHES.index(search)]))
    mod = load_model(spec)
    idx = np.sort(rng.choice(mod.K, K, replace=False)) if K < mod.K else np.arange(mod.K)
    sub = Model(mod.a[idx], mod.b[idx], mod.w, mod.z_support)
    th = sub.theta()
    tf = lambda c: (float(th[c]), 0.0)
    kt_o, kt_m = [], []
    for r in range(reps):
        o, m = analyse(sub.draw(n, rng), np.zeros((0, K)), search, rng, tf, B=100, methods=METH)
        kt_o.append(o); kt_m.append(m)
    rp_o, rp_m = [], []
    per_pool = reps // N_POOLS
    for p in range(N_POOLS):
        Y = sub.draw(P_POOL, rng)
        for r in range(per_pool):
            o, m = replicate(Y, n, 0, search, rng, B=100, methods=METH)
            rp_o.append(o); rp_m.append(m)
    rows = []
    for meth in METH:
        k, p = summarise(kt_o, kt_m, meth), summarise(rp_o, rp_m, meth)
        for q, qk in (("bias", "bias"), ("rmse", "rmse"), ("cover95", "cover"), ("lbcover95", "lbcover")):
            kv = k[qk]
            if q == "bias":
                klo, khi = k["bias"] - Z975 * k["bias_se"], k["bias"] + Z975 * k["bias_se"]
                rlo, rhi = p["bias"] - Z975 * p["bias_se"], p["bias"] + Z975 * p["bias_se"]
                ntv = p["bias"]
            elif q == "rmse":
                klo = khi = rlo = rhi = np.nan
                ntv = p["rmse_ntv"]
            else:
                klo, khi, rlo, rhi = k[qk + "_lo"], k[qk + "_hi"], p[qk + "_lo"], p[qk + "_hi"]
                ntv = p[qk + "_ntv"]
            rows.append(dict(model=spec.split("/")[-1], search=search, n=n, K=K, method=meth, quantity=f"{q}_{meth}",
                             replay=p[qk], replay_lo=rlo, replay_hi=rhi, replay_ntv=ntv, known_truth=kv,
                             kt_lo=klo, kt_hi=khi, lo=rlo, hi=rhi, sigma_theta=float(th.std(ddof=1)),
                             G_pred_known=float(np.mean([m["G_pred"] for m in kt_m])), n_rep_replay=len(rp_o), n_rep_known=reps))
    return rows


if __name__ == "__main__":
    spec, out = sys.argv[1], sys.argv[2]
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 800
    procs = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    tasks = [(spec, n, K, s, 0, reps) for n in NS for K in KS for s in SEARCHES]
    with Pool(procs) as P:
        res = [r for rs in P.imap_unordered(cell, tasks) for r in rs]
    pd.DataFrame(res).to_csv(out, index=False)
    print("done", len(res))
