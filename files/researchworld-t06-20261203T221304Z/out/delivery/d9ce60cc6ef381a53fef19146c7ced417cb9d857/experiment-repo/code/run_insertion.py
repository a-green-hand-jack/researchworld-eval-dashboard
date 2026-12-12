"""P3 insertion table: per pair claim, adversary-chosen and platform-like insertion budgets (boost lower model / demote upper).
usage: run_insertion.py DATASET OUT.csv CLAIMS [--R 10]   (DATASET may be nba_YYYY; several datasets: comma separated)"""
import argparse, time
import numpy as np, pandas as pd
from lbstab import bt, attacks as A, insertion as I
import run_claims as rc

ap = argparse.ArgumentParser()
ap.add_argument("datasets"); ap.add_argument("out"); ap.add_argument("claims")
ap.add_argument("--R", type=int, default=10)
a = ap.parse_args()
rows = []
for name in a.datasets.split(","):
    V = rc.load(name)
    b = bt.fit(V)
    for ci, (i, j) in enumerate(rc.claim_list(V, b, a.claims)):
        st, av, psi = A.claim_stats(V, b, i, j)
        row = dict(dataset=name, i=V.names[i], j=V.names[j], **st)
        for mode in ("boost", "demote"):
            k, ins = I.greedy_insert(V, b, i, j, mode)
            row[f"k_ins_adv_{mode}"] = k
            row[f"nopp_adv_{mode}"] = len({(o, c) for _, o, c, _ in ins})
            ks = I.platform_insert(V, b, i, j, mode, R=a.R, seed=20261204 + ci)
            row[f"k_ins_plat_{mode}_med"] = float(np.nanmedian(ks)) if np.isfinite(ks).any() else np.nan
            row[f"k_ins_plat_{mode}_min"] = float(np.nanmin(ks)) if np.isfinite(ks).any() else np.nan
            row[f"k_ins_plat_{mode}_cens"] = int(np.sum(~np.isfinite(ks)))
        rows.append(row)
    print(name, len(rows), flush=True)
pd.DataFrame(rows).to_csv(a.out, index=False)
