"""Stage 3: per-instance reliability metrics from raw estimator runs.
Output: tidy table (one row per dataset/model/seed/estimator/budget/instance)."""
import argparse, glob, os, sys, re
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.metrics import vs_reference, run_to_run, valid_topk

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--raw", default="/hutian/work/raw")
ap.add_argument("--out", default="/hutian/work/analysis")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
ref = {}
for f in glob.glob(f"{a.cache}/{a.dataset}_s*_*.npz"):
    z = np.load(f)
    ref[os.path.basename(f)[len(a.dataset) + 1:-4]] = (z["phi"], float(z["auc"]), float(z["acc"]))
rows = []
for f in sorted(glob.glob(f"{a.raw}/{a.dataset}_*_m*.npz")):
    mt = re.match(rf".*/{a.dataset}_(.+)_m(\d+)\.npz", f)
    est, m = mt.group(1), int(mt.group(2))
    z = np.load(f)
    ph, used, cfgs = z["phi_hat"].astype(float), z["n_eval"], [str(c) for c in z["configs"]]
    for c, cfg in enumerate(cfgs):
        seed, model = int(cfg.split("_")[0][1:]), cfg.split("_")[1]
        phi = ref[cfg][0]
        N = len(phi)
        vr = vs_reference(ph[c], phi)
        rr = run_to_run(ph[c])
        s = -np.sort(-np.abs(phi), axis=-1)
        nrm = np.linalg.norm(phi, axis=-1)
        df = pd.DataFrame(dict(dataset=a.dataset, model=model, seed=seed, est=est, m=m, inst=np.arange(N), d=phi.shape[1],
                               m_used=used.mean(1),
                               valid1=valid_topk(phi, 1), valid3=valid_topk(phi, 3),
                               gap1=(s[:, 0] - s[:, 1]) / np.maximum(nrm, 1e-12), gap3=(s[:, 2] - s[:, 3]) / np.maximum(nrm, 1e-12),
                               phi_norm=nrm,
                               bias_rel=np.linalg.norm(ph[c].mean(1) - phi, axis=-1) / np.maximum(nrm, 1e-12)))
        for k, v in vr.items():
            df[k] = v.mean(1)
        df["rel_l2_med"] = np.median(vr["rel_l2"], axis=1)
        for k, v in rr.items():
            df[k] = v
        rows.append(df)
out = pd.concat(rows, ignore_index=True)
out.to_parquet(f"{a.out}/instance_metrics_{a.dataset}.parquet")
mdl = pd.DataFrame([dict(dataset=a.dataset, cfg=k, auc=v[1], acc=v[2]) for k, v in ref.items()])
mdl.to_csv(f"{a.out}/model_quality_{a.dataset}.csv", index=False)
print(out.shape)
