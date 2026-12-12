"""Stage 1: payoff tables (all 2^d coalitions) for the explained instances.

usage: python stage_tables.py DATASET MODEL VARIANT CHUNK NCHUNKS
VARIANT 0 = the main model (seed 0, full training set); v>=1 = refit on a bootstrap resample, seed v.
"""
import sys, time, os
import numpy as np
from study import *
from models import train, predict_pos
from payoff import full_table

ds, kind, var, ci, nc = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
D, inst, B = setup(ds)
fz = D["fz"]
model = train(kind, fz.expand(D["Ctr"]), D["ytr"], seed=var, bootstrap=var > 0)
mine = np.array_split(np.arange(len(inst)), nc)[ci]
out = f"{WORK}/tables/{ds}"
os.makedirs(out, exist_ok=True)
tabs = []
t0 = time.time()
for n, i in enumerate(mine):
    tabs.append(full_table(model, fz, D["Cte"][inst[i]], B))
    if (n + 1) % 5 == 0:
        print(f"HUTIAN_PROGRESS {ds} {kind} v{var} {n + 1}/{len(mine)} {time.time() - t0:.0f}s", flush=True)
np.savez(f"{out}/{kind}_v{var}_c{ci}of{nc}.npz", idx=mine, inst=inst[mine], tables=np.stack(tabs))
print("done", flush=True)
