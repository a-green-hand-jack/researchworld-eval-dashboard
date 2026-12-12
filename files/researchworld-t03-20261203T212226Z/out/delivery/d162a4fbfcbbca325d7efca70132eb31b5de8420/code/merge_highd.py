"""Join the parts written by stage_highd.py into results/highd/MODEL.npz."""
import glob, os
import numpy as np
from study import *

os.makedirs(f"{RESULTS}/highd", exist_ok=True)
for kind in ("lr", "rf", "xgb", "mlp"):
    fs = sorted(glob.glob(f"{WORK}/highd_parts/{kind}_*.npz"), key=lambda p: int(p.rsplit("_", 1)[1][:-4]))
    if not fs:
        continue
    Z = [np.load(f) for f in fs]
    np.savez_compressed(f"{RESULTS}/highd/{kind}.npz", **{k: np.concatenate([z[k] for z in Z]) for k in ("phi", "proxy", "meta", "inst")},
                        budgets=Z[0]["budgets"], m=Z[0]["m"])
    print(kind, sum(len(z["inst"]) for z in Z), "instances")
