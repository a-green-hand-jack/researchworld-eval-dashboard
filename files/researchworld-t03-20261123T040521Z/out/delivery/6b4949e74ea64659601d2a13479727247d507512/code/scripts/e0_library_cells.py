"""E0b: the library itself on the main cells (review M2).  For a seed-0 cell, run shap.KernelExplainer 0.51.0 (shipped default:
nsamples = 2d+2048, l1_reg='num_features(10)'; and l1_reg=False) and the re-implementation of shapaudit on the exact table,
R reruns per instance, same background and instances, scored against phi* of the table.  One row per (instance, arm, implementation).
Writes results/e0_library_<cell>.csv (rewritten after every instance, so a partial run is usable)."""
import sys, json, time, argparse, warnings; sys.path.insert(0, __file__.rsplit("/scripts", 1)[0])
import numpy as np, pandas as pd, shap
from shapaudit import cells, metrics as M, runs
warnings.filterwarnings("ignore")
ap = argparse.ArgumentParser()
ap.add_argument("--cell"); ap.add_argument("--n_inst", type=int, default=100); ap.add_argument("--R", type=int, default=20)
ap.add_argument("--arms", default="kshap_default,kshap_l1off"); ap.add_argument("--out", default=None)
a = ap.parse_args()
cdir = f"{cells.WORK}/cells/{a.cell}"
meta = json.load(open(f"{cdir}/meta.json")); mz = np.load(f"{cdir}/meta.npz")
ds, enc, mod, bg_idx, inst_idx, _ = cells.setup(meta["dataset"], meta["d_sub"], meta["model"], meta["seed"], meta["m"], meta["n_inst"], out=meta.get("output", "prob"))
d = ds.d
f = lambda X: mod.predict(enc(X))
bg = ds.X[bg_idx]
N = 2 * d + 2048
out = a.out or f"/hutian/repo/results/e0_library_{a.cell}.csv"
rows = []
for t in range(min(a.n_inst, meta["n_inst"])):
    x = ds.X[inst_idx[t]]; phis = mz["phi_star"][t]
    var = cells.varying(ds, x, bg_idx)
    orc = runs._oracle(meta, cdir, t, ds, enc, mod, bg_idx, inst_idx, var, d)
    for arm in a.arms.split(","):
        live, mine = np.zeros((a.R, d)), np.zeros((a.R, d))
        t0 = time.perf_counter()
        for r in range(a.R):
            np.random.seed(2000 + r)
            ex = shap.KernelExplainer(f, bg)
            live[r] = ex.shap_values(x[None], nsamples=N, l1_reg="num_features(10)" if arm == "kshap_default" else False, silent=True)[0]
        t_live = (time.perf_counter() - t0) / a.R
        for r in range(a.R):
            ph, _ = runs.run_arm(arm, orc, N, np.random.default_rng(7000 + r)); mine[r, var] = ph
        for impl, X in (("library", live), ("reimpl", mine)):
            row = dict(cell=a.cell, inst=t, arm=arm, impl=impl, N=N, d=d, n_var=len(var), R=a.R, sec_per_run=t_live if impl == "library" else np.nan)
            for k in (1, 3, 5):
                row[f"r{k}"] = float(M.exact_topk(X, phis, k).mean())
            row["mean_ok3"] = bool(M.exact_topk(X.mean(0, keepdims=True), phis, 3)[0])
            row["rel_bias"] = float(np.linalg.norm(X.mean(0) - phis) / np.linalg.norm(phis))
            row["nonzero_mean"] = float((np.abs(X) > 1e-12).sum(1).mean())
            rows.append(row)
    pd.DataFrame(rows).to_csv(out, index=False)
    print(t, flush=True)
