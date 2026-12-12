"""Stage 2a: exact Shapley vectors of every model variant; model-multiplicity agreement.

usage: python stage_exact.py DATASET MODEL
writes results/exact/DATASET_MODEL.npz  (phi[var, inst, d], v_full[var, inst], v_empty[var, inst], inst)
       results/multiplicity/DATASET_MODEL.csv  (agreement of each variant's exact vector with variant 0)
"""
import os, sys
import numpy as np
import pandas as pd
from study import *
from tablesio import load_tables
from payoff import exact_shapley
from metrics import cross_ref, truth_gaps

ds, kind = sys.argv[1], sys.argv[2]
D, inst, B = setup(ds)
d = D["fz"].d
nv = CONFIG[ds]["n_var"]
phis, vf, ve = [], [], []
for var in range(nv + 1):
    T = load_tables(ds, kind, var, len(inst))
    phis.append(np.stack([exact_shapley(t, d) for t in T]))
    vf.append(T[:, -1].copy())
    ve.append(T[:, 0].copy())
    print("variant", var, "done", flush=True)
phis = np.stack(phis)
os.makedirs(f"{RESULTS}/exact", exist_ok=True)
os.makedirs(f"{RESULTS}/multiplicity", exist_ok=True)
np.savez_compressed(f"{RESULTS}/exact/{ds}_{kind}.npz", phi=phis, v_full=np.stack(vf), v_empty=np.stack(ve), inst=inst)
rows = []
for var in range(1, nv + 1):
    for i in range(len(inst)):
        r = dict(dataset=ds, model=kind, variant=var, inst=i)
        r.update(cross_ref(phis[0, i], phis[var, i]))
        r["pred_main"], r["pred_var"] = float(vf[0][i]), float(vf[var][i])
        rows.append(r)
pd.DataFrame(rows).to_csv(f"{RESULTS}/multiplicity/{ds}_{kind}.csv", index=False)
