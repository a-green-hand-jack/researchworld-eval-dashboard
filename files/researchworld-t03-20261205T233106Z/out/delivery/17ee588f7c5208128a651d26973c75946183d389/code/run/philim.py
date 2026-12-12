"""phi_lim of `shap_default` (Brief rev. 5 R2): the default's own large-budget limit, the mean of N_RUNS runs at
MULT x the library-default number of coalitions, protocol F, on the first N_LIM prepared instances (strata interleaved).
usage: philim.py DATASET MODEL N_LIM N_RUNS MULT   -> $SHAPREL_OUT/lim/<dataset>_<model>.npz
Only meaningful where the default is stochastic / selective (d > 10); for d <= 10 the default is the exact value."""
import sys, time, pickle, os; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import models, shapley as S
from setup_cell import *
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from run_grid import EXPLAINERS, run_seed

dn, mn, n_lim, n_runs, mult = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
with open(cell_path(dn, mn), "rb") as fh:
    cell = pickle.load(fh)
rec, model = cell["rec"], cell["model"]
d = rec["d"]; m = mult * S.library_default_m(d)
n = min(n_lim, len(rec["idx"]))
phi = np.zeros((n, n_runs, d)); rows = np.zeros((n, n_runs), np.int64); secs = np.zeros((n, n_runs))
t0 = time.time()
for i in range(n):
    for r in range(n_runs):
        cf = models.Counted(model); t = time.time()
        phi[i, r] = EXPLAINERS["shap_default"](cf, rec["X"][i], rec["bgF"], m, run_seed(dn, mn, "lim", i, m, r))
        rows[i, r] = cf.rows; secs[i, r] = time.time() - t
    if i % 5 == 0: print(dn, mn, "inst", i, f"{time.time()-t0:.0f}s", flush=True)
os.makedirs(os.path.join(OUT, "lim"), exist_ok=True)
np.savez_compressed(os.path.join(OUT, "lim", f"{dn}_{mn}.npz"), inst=np.arange(n), phi=phi.mean(1), phi_runs=phi.astype(np.float32),
                    m=m, n_runs=n_runs, rows=rows, secs=secs)
print("done", f"{time.time()-t0:.0f}s", "run-to-run rel spread at m_lim:",
      float(np.mean(np.linalg.norm(phi[:, 0] - phi[:, 1], axis=1) / np.linalg.norm(phi.mean(1), axis=1))) if n_runs > 1 else None)
