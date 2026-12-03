"""H5: variation of a deterministic explainer (interventional TreeSHAP, probability output) under
(a) redrawing the 50-row background (6 draws), (b) retraining the model with another random seed (6 models, same split,
original background).  Trees only (rf, xgb), all datasets, same 60/40 instances as the main grid.
python -I /work/code/run_noise.py"""
import os
for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[v] = "1"
import sys, time, warnings
sys.path.insert(0, "/work/code"); warnings.filterwarnings("ignore")
import numpy as np
from multiprocessing import Pool
from sklearn.model_selection import train_test_split
import run_main as rm
from common import *

J = 6
def do_noise(args):
    ds, mk = args
    out = f"{rm.OUT}/noise/{ds}_{mk}.npz"
    if os.path.exists(out): return out
    P = rm.load_cell(ds, mk, 0); N = rm.n_inst_of(ds); X = P["X"][:N]
    X_all, y = load_dataset(ds)
    Xtr, Xte, ytr, yte = train_test_split(X_all.values, y, test_size=0.3, stratify=y, random_state=0)   # same split as prepare()
    bgs = [Xtr[np.random.RandomState(2000 + j).choice(len(Xtr), 50, replace=False)] for j in range(J)]
    phi_bg = np.stack([tree_exact(P["model"], b, X) for b in bgs])                    # (J, N, d[,2])
    phi_rt = []
    for j in range(J):
        m = make_model(mk, 10 + j).fit(Xtr, ytr)
        phi_rt.append(tree_exact(m, P["bg"], X))
    phi_rt = np.stack(phi_rt)
    if phi_bg.ndim == 4: phi_bg, phi_rt = phi_bg[..., 1], phi_rt[..., 1]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez_compressed(out, phi_bg=phi_bg, phi_rt=phi_rt)
    return out

if __name__ == "__main__":
    t0 = time.time()
    tasks = [(d, m) for d in rm.DATASETS for m in ("rf", "xgb")]
    with Pool(4) as pool:
        for r in pool.imap_unordered(do_noise, tasks): print(r, round(time.time() - t0), flush=True)
