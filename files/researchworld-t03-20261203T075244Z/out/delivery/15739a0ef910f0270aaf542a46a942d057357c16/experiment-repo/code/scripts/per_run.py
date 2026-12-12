"""Per-run table: one row per (dataset, model, model_seed, instance, explainer, budget, run) with the top-3 feature set
(three feature indices, sorted ascending), whether it equals the exact top-3 set, and the relative L2 error to the exact attribution.
The full phi_hat vectors are not stored; they are regenerated bit-for-bit by run_est.py (designs are seeded by
(dataset, explainer, budget, instance, run)).  Output: results/runs_{dataset}.parquet"""
import argparse, glob, os, re, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--raw", default="/hutian/work/raw")
ap.add_argument("--out", default="results")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
phis = {os.path.basename(f)[len(a.dataset) + 1:-4]: np.load(f)["phi"] for f in glob.glob(f"{a.cache}/{a.dataset}_s*_*.npz")}
parts = []
for f in sorted(glob.glob(f"{a.raw}/{a.dataset}_*_m*.npz")):
    est, m = re.match(rf".*/{a.dataset}_(.+)_m(\d+)\.npz", f).groups()
    z = np.load(f)
    ph, used, cfgs = z["phi_hat"].astype(float), z["n_eval"], [str(c) for c in z["configs"]]
    for c, cfg in enumerate(cfgs):
        phi = phis[cfg]
        N, R, d = ph[c].shape
        t3 = np.sort(np.argsort(-np.abs(ph[c]), axis=-1)[..., :3], axis=-1)  # (N,R,3)
        ref3 = np.sort(np.argsort(-np.abs(phi), axis=-1)[..., :3], axis=-1)  # (N,3)
        rel = np.linalg.norm(ph[c] - phi[:, None, :], axis=-1) / np.maximum(np.linalg.norm(phi, axis=-1), 1e-12)[:, None]
        ii, rr = np.meshgrid(np.arange(N), np.arange(R), indexing="ij")
        parts.append(pd.DataFrame(dict(
            dataset=a.dataset, model=cfg.split("_")[1], model_seed=int(cfg.split("_")[0][1:]), instance_id=ii.ravel().astype(np.int32),
            explainer=est, budget=np.int32(m), run=rr.ravel().astype(np.int8), n_evals=used.ravel(),
            top3_f1=t3[..., 0].ravel().astype(np.int16), top3_f2=t3[..., 1].ravel().astype(np.int16), top3_f3=t3[..., 2].ravel().astype(np.int16),
            top3_exact=(t3 == ref3[:, None, :]).all(-1).ravel(), rel_l2=rel.ravel().astype(np.float32))))
out = pd.concat(parts, ignore_index=True)
out.to_parquet(f"{a.out}/runs_{a.dataset}.parquet", index=False)
print(out.shape)
