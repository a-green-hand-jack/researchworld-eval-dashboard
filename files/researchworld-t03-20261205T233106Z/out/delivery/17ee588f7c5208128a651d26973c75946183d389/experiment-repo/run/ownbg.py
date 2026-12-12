"""Protocol R, sampler part (experiment-repo#6, item 1): the exact (or closed-form / TreeSHAP) attribution of the game defined by the
K=100 background that each protocol-R run itself drew, for the first N prepared instances, the 3 protocol-R budgets and all R runs.
usage: ownbg.py DATASET MODEL EXPLAINER [N_INST]   -> $SHAPREL_OUT/ownbg/<dataset>_<model>_<explainer>.npz  phi_own (n, 3, R, d)
The backgrounds are regenerated from the run seeds of run_grid.py (same SeedSequence, first draw of the generator), so run (i, m, r) of
the stored grid is compared with the value of its own game. A check against the stored runs is printed: where a stored run is itself
exact (shap_l1off at m = 2^d-2, d <= 10) it must equal phi_own.
Not run for the German MLP (d = 20, no exact reference at this cost: 2^20 coalitions per run)."""
import sys, time, pickle, os; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import data, shapley as S, analysis as A
from setup_cell import *
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from run_grid import GRIDS_R, run_seed

dn, mn, ex = sys.argv[1:4]
n_inst = int(sys.argv[4]) if len(sys.argv) > 4 else 100
with open(cell_path(dn, mn), "rb") as fh:
    cell = pickle.load(fh)
rec, model = cell["rec"], cell["model"]
d = rec["d"]; grid = GRIDS_R[d]
D = data.load(dn); Xtr, ytr, Xte, yte = split(D)
R = A.load_runs(dn, mn, ex, "R", OUT)
n = min(n_inst, R["phi"].shape[0]); nR = R["phi"].shape[2]
assert mn != "mlp" or d <= 12, "German MLP: not run"
phi = np.zeros((n, len(grid), nR, d), np.float32)


def own(x, bg):
    if mn == "lr":
        return S.lr_closed_form(model, x, bg)
    if mn in ("rf", "xgb"):
        p = S.tree_shap(model, x, bg)
        if abs(p.sum() - (model(x[None])[0] - model(bg).mean())) < 1e-5: return p
    return S.exact_enum(model, x, bg)


t0 = time.time()
for i in range(n):
    for bi, m in enumerate(grid):
        for r in range(nR):
            rng = run_seed(dn, mn, ex, "R", i, m, r)
            bg = make_bg(Xtr, K_BG, int(rng.integers(2 ** 31)))
            phi[i, bi, r] = own(rec["X"][i], bg)
    if i % 10 == 0: print(dn, mn, ex, "inst", i, f"{time.time()-t0:.0f}s", flush=True)
os.makedirs(os.path.join(OUT, "ownbg"), exist_ok=True)
np.savez_compressed(os.path.join(OUT, "ownbg", f"{dn}_{mn}_{ex}.npz"), phi_own=phi, grid=np.array(grid), inst=np.arange(n))
if ex == "shap_l1off" and d <= 10:       # last grid point = 2^d - 2 coalitions = full enumeration: the stored run is exact for its own game
    diff = np.abs(R["phi"][:n, -1] - phi[:, -1]).max()
    print("check: max |stored l1off run at full enumeration - own-background exact| =", diff)
print("done", f"{time.time()-t0:.0f}s")
