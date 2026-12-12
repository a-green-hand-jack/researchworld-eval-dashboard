"""Validation core (Claim C1): are the references behind the verdicts valid?
modes:
  core   DATASET MODEL        d<=12: closed form / TreeSHAP vs full enumeration, all prepared instances (protocol F bg)
  enum20 DATASET MODEL N      d=20: stored reference vs full enumeration (2^20 coalitions) on the first N instances
  conv   DATASET MODEL        stored 'converged_perm' reference vs an independent re-run (different seeds), all instances
Writes $SHAPREL_OUT/validation/<mode>_<dataset>_<model>.npz"""
import sys, time, pickle, os; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import data, models, shapley as S, metrics as M
from setup_cell import *

mode, dn, mn = sys.argv[1:4]
with open(cell_path(dn, mn), "rb") as fh:
    cell = pickle.load(fh)
rec, model = cell["rec"], cell["model"]
X, bg, ref, d = rec["X"], rec["bgF"], rec["phiF"], rec["d"]
os.makedirs(os.path.join(OUT, "validation"), exist_ok=True)
t0 = time.time()
if mode == "core":
    if mn == "lr": other = lambda x: S.lr_closed_form(model, x, bg)
    elif mn in ("rf", "xgb"): other = lambda x: S.tree_shap(model, x, bg)
    else: sys.exit("mlp: enumeration is the reference")
    n = len(X)
elif mode == "enum20":
    n = int(sys.argv[4]); other = lambda x: S.exact_enum(model, x, bg)
elif mode == "conv":
    n = len(X); other = None
res = np.zeros((n, d))
for i in range(n):
    if mode == "conv":
        res[i] = S.permutation_own(model, X[i], bg, 2 ** 15, np.random.default_rng(BASE_SEED + 900000 + i))
    else:
        res[i] = other(X[i])
    if i % 10 == 0: print(mode, dn, mn, i, f"{time.time()-t0:.0f}s", flush=True)
if mode == "core":
    exact = np.array([S.exact_enum(model, x, bg) for x in X]); a, b = res, exact
else:
    a, b = res, ref[:n]
m = M.all_vs_ref(a, b)
print(mode, dn, mn, "n", n, "max|diff|", np.abs(a - b).max(), "max rel L2", m["rel_l2"].max(),
      "min Cap3", m["cap3"].min(), "kind(stored ref)", rec["kindF"])
np.savez_compressed(os.path.join(OUT, "validation", f"{mode}_{dn}_{mn}.npz"), a=a, b=b, **m)
