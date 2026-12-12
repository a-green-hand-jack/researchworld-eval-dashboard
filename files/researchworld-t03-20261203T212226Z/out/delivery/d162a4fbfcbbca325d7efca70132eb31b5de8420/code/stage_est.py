"""Stage 2b: R independent runs of one estimator per instance and budget; per-instance reliability metrics.

usage: python stage_est.py DATASET MODEL ESTIMATOR
writes results/per_instance/DATASET_MODEL_ESTIMATOR.csv.gz and results/raw/DATASET_MODEL_ESTIMATOR.npz (R runs of every instance and budget; Git LFS)
"""
import os, sys, time
import numpy as np
import pandas as pd
from study import *
from tablesio import load_tables
from payoff import exact_shapley
from estimators import ESTIMATORS
from models import MODELS
import metrics

ds, kind, est = sys.argv[1], sys.argv[2], sys.argv[3]
D, inst, B = setup(ds)
d = D["fz"].d
T = load_tables(ds, kind, 0, len(inst))
bud = budgets(d, capped=(est != "perm"))
ids = [list(CONFIG).index(ds), MODELS.index(kind), list(ESTIMATORS).index(est)]
f = ESTIMATORS[est]
raw = np.zeros((len(inst), len(bud), R, d), dtype=np.float32)
rows = []
t0 = time.time()
for i in range(len(inst)):
    v = T[i]
    ref = exact_shapley(v, d)
    gaps = metrics.truth_gaps(ref)
    for bi, (lab, m) in enumerate(bud.items()):
        rng = np.random.default_rng([SEED, *ids, i, bi])
        phi = np.stack([f(v, d, m, rng) for _ in range(R)])
        raw[i, bi] = phi
        row = dict(dataset=ds, model=kind, estimator=est, inst=i, budget=lab, m=m, d=d,
                   exact_enum=int(est != "perm" and m >= 2 ** d - 2), pred=float(v[-1]), base=float(v[0]))
        row.update(gaps)
        row.update(metrics.run_to_run(phi))
        row.update(metrics.vs_truth(phi, ref))
        rows.append(row)
    if (i + 1) % 10 == 0:
        print(f"HUTIAN_PROGRESS {ds} {kind} {est} inst {i + 1}/{len(inst)} {time.time() - t0:.0f}s", flush=True)
os.makedirs(f"{RESULTS}/per_instance", exist_ok=True)
os.makedirs(f"{RESULTS}/raw", exist_ok=True)
pd.DataFrame(rows).to_csv(f"{RESULTS}/per_instance/{ds}_{kind}_{est}.csv.gz", index=False)
np.savez_compressed(f"{RESULTS}/raw/{ds}_{kind}_{est}.npz", phi=raw, budgets=np.array(list(bud)), m=np.array(list(bud.values())))
print("done", time.time() - t0, flush=True)
