"""Background-sample study (Brief section 2/6, C5b): exact Shapley values (same game, different background draws).
usage: bgstudy.py DATASET MODEL N_INST   Writes $SHAPREL_OUT/bgstudy/<dataset>_<model>.npz
       bgstudy.py DATASET MODEL N_INST K J0 J1   only background draws J0..J1-1 of size K -> $SHAPREL_OUT/bgstudy_parts/<dataset>_<model>_K<K>_<J0>-<J1>.npz
       (run/merge_bgparts.py DATASET MODEL assembles the parts into the full file; same seeds, so parts and the single job give the same numbers)
For K in {10,50,100,500}, 20 independent K-row backgrounds from the training set, exact phi per draw (reference())
for the first N_INST prepared instances; compared with phi*_R (K_ref background) and across draws."""
import sys, time, pickle, os; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import data, models, shapley as S
from setup_cell import *

dn, mn, n_inst = sys.argv[1], sys.argv[2], int(sys.argv[3])
with open(cell_path(dn, mn), "rb") as fh:
    cell = pickle.load(fh)
rec, model = cell["rec"], cell["model"]
D = data.load(dn); Xtr, ytr, Xte, yte = split(D)
n = min(n_inst, len(rec["idx"])); d = rec["d"]
Ks, ND = [10, 50, 100, 500], 20
part = len(sys.argv) > 4
if part: Kp, j0, j1 = int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
phi = np.zeros((len(Ks), ND, n, d))
t0 = time.time()
for ki, K in enumerate(Ks):
    if part and K != Kp: continue
    for j in (range(j0, j1) if part else range(ND)):
        bg = make_bg(Xtr, min(K, len(Xtr)), BASE_SEED + 100000 + 1000 * K + j)
        for i in range(n):
            phi[ki, j, i], kind = reference(model, rec["X"][i], bg, d, 2 ** 13, np.random.default_rng(BASE_SEED + i))
    print(dn, mn, "K", K, f"{time.time()-t0:.0f}s", flush=True)
if part:
    os.makedirs(os.path.join(OUT, "bgstudy_parts"), exist_ok=True)
    np.savez_compressed(os.path.join(OUT, "bgstudy_parts", f"{dn}_{mn}_K{Kp}_{j0}-{j1}.npz"), phi=phi[Ks.index(Kp), j0:j1], K=Kp, j0=j0, j1=j1, kind=kind)
    print("done part"); sys.exit(0)
os.makedirs(os.path.join(OUT, "bgstudy"), exist_ok=True)
np.savez_compressed(os.path.join(OUT, "bgstudy", f"{dn}_{mn}.npz"), phi=phi, Ks=np.array(Ks), kind=kind)
print("done")
