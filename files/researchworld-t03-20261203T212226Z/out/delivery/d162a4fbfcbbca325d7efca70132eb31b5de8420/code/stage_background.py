"""Stage 3: variation of the *exact* attribution caused by drawing a different random background sample.

usage: python stage_background.py DATASET MODEL [K0 K1]
With K0 K1 only draws K0..K1-1 are computed and written to $WORK/background_parts/ (merge_background.py joins them);
this only splits the same computation over jobs, the draws are identical.
For N_INST instances and K independent background draws (size NB, from the training rows) the exact Shapley vector
is computed.  writes results/background/DATASET_MODEL.npz  (phi[K, N_INST, d])
"""
import os, sys
import numpy as np
from study import *
from models import train
from payoff import full_table, exact_shapley

K = 20
ds, kind = sys.argv[1], sys.argv[2]
K0, K1 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, K)
D, inst, B0 = setup(ds)
N_INST = min(50, len(inst))               # 50 instances where available (acs_emp: 30)
fz = D["fz"]
d = fz.d
model = train(kind, fz.expand(D["Ctr"]), D["ytr"], seed=0)
phi = np.zeros((K1 - K0, N_INST, d))
for k in range(K0, K1):
    B = D["Ctr"][np.random.RandomState(1000 + k).choice(len(D["Ctr"]), NB, replace=False)]
    for i in range(N_INST):
        phi[k - K0, i] = exact_shapley(full_table(model, fz, D["Cte"][inst[i]], B), d)
    print(f"HUTIAN_PROGRESS background {ds} {kind} draw {k + 1}/{K}", flush=True)
if (K0, K1) != (0, K):
    os.makedirs(f"{WORK}/background_parts", exist_ok=True)
    np.savez_compressed(f"{WORK}/background_parts/{ds}_{kind}_{K0}.npz", phi=phi, inst=inst[:N_INST])
    sys.exit()
os.makedirs(f"{RESULTS}/background", exist_ok=True)
np.savez_compressed(f"{RESULTS}/background/{ds}_{kind}.npz", phi=phi, inst=inst[:N_INST])
