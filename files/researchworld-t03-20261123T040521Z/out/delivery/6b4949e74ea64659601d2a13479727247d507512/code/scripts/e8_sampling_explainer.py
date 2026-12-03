"""E8: shap.SamplingExplainer 0.51.0 (live library, run as published) on the seed-0 main cells, scored against the exact phi* of the table.
SamplingExplainer draws single background rows per coalition, so it cannot be simulated on the value table; it is run live.  nsamples grid
{1000 (= the shipped 'auto'), 4000, 16000, 31000, 64000} (total, ~2 model rows per sample; 31000 ~ the rows of the shipped KernelSHAP default, (2d+2048) x 30); cost = rows passed to the model (counted).  n_inst instances x R reruns (np.random reseeded per run).
Writes results/e8_sampling_<cell>.csv (rewritten after every instance).
usage: PYTHONPATH=. python3 scripts/e8_sampling_explainer.py --cell german_dfull_lr_s0 [--n_inst 30] [--R 20]"""
import sys, json, time, argparse, warnings; sys.path.insert(0, __file__.rsplit("/scripts", 1)[0])
import numpy as np, pandas as pd, shap
from shapaudit import cells, metrics as M
warnings.filterwarnings("ignore")
ap = argparse.ArgumentParser()
ap.add_argument("--cell"); ap.add_argument("--n_inst", type=int, default=30); ap.add_argument("--R", type=int, default=20)
ap.add_argument("--ns", default="1000,4000,16000,31000,64000"); ap.add_argument("--out", default=None)
a = ap.parse_args()
cdir = f"{cells.WORK}/cells/{a.cell}"
meta = json.load(open(f"{cdir}/meta.json")); mz = np.load(f"{cdir}/meta.npz")
ds, enc, mod, bg_idx, inst_idx, _ = cells.setup(meta["dataset"], meta["d_sub"], meta["model"], meta["seed"], meta["m"], meta["n_inst"], out=meta.get("output", "prob"))
d = ds.d; cnt = [0]
def f(X):
    cnt[0] += len(X); return mod.predict(enc(X))
bg = ds.X[bg_idx]
out = a.out or f"/hutian/repo/results/e8_sampling_{a.cell}.csv"
rows = []
for t in range(min(a.n_inst, meta["n_inst"])):
    x = ds.X[inst_idx[t]]; phis = mz["phi_star"][t]
    var = cells.varying(ds, x, bg_idx)
    for ns in map(int, a.ns.split(",")):
        X = np.zeros((a.R, d)); t0 = time.perf_counter(); cnt[0] = 0
        for r in range(a.R):
            np.random.seed(4000 + r)
            X[r] = shap.SamplingExplainer(f, bg).shap_values(x[None], nsamples=ns, silent=True)[0]
        row = dict(cell=a.cell, inst=t, nsamples=ns, d=d, n_var=len(var), R=a.R, rows_per_run=cnt[0] / a.R, sec_per_run=(time.perf_counter() - t0) / a.R)
        for k in (1, 3, 5): row[f"r{k}"] = float(M.exact_topk(X, phis, k).mean())
        row["mean_ok3"] = bool(M.exact_topk(X.mean(0, keepdims=True), phis, 3)[0])
        row["rel_l2"] = float(np.mean(np.linalg.norm(X - phis, axis=1) / np.linalg.norm(phis)))
        rows.append(row)
    pd.DataFrame(rows).to_csv(out, index=False); print(t, flush=True)
