"""Where does the independence sandwich (th_var_sw) fall short? Linearise the fraction-map estimator, c'beta_hat - c'beta* ~ mean_i u_i with
u_i = c'M^-1 phi_i e_i, e_i = y_i - phi_i'beta* (beta* the exact population projection), draw R assignments, and split the variance of
sum_i u_i into the diagonal part (units independent: the sandwich), covariances between units at graph distance 1, at distance 2
(sharing a neighbour) and farther. Compares with the variance of the actual estimator.

python experiments/check_dependence.py -> results/check_dependence.csv"""
import sys
import time

sys.path.insert(0, ".")
import numpy as np
import pandas as pd
import scipy.sparse as sp
from experiments.common import *  # noqa
from gatelib import features as ft

CELLS = [("er", 40, "sat", 0.0), ("er", 40, "sat", 0.5), ("ba", 40, "sat", 0.5), ("sbm", 40, "sat", 0.5), ("ws", 40, "sat", 0.5),
         ("stanford3", None, "sat", 0.0), ("stanford3", None, "sat", 0.5), ("egofb", None, "sat", 0.0), ("egofb", None, "sat", 0.5),
         ("egofb", None, "linear", 0.0), ("egofb", None, "linear", 0.5)]
R = 2000
rows = []
for g, deg, mn, bd in CELLS:
    t0 = time.time()
    A = graphs.make(g) if deg is None else graphs.make(g, n=3000, mean_deg=deg, seed=1)
    cell = sim.Cell(A, mech.get(mn, beta_deg=bd), sigma=1.0, seed=seed_of("main", g, 1, "a"))
    e = cell.expo
    n = e.n
    out = th.population(e.d, 0.5, cell.mech, cell.a, "frac", sigma=1.0)
    beta = out["beta"]
    c = np.concatenate([[0.0], ft.contrast("frac", e.d, 0.5, e.dbar, e.ld)])
    rng = np.random.default_rng(seed_of("dep", g, deg, mn, bd))
    U = np.empty((n, R), np.float32)
    ests = np.empty(R)
    Ms = np.zeros((3, 3))
    PhiStore = []
    chunk = 250
    for s in range(0, R, chunk):
        T = (rng.random((n, chunk)) < 0.5).astype(float)
        F, Z, F2 = e.exposures(T)
        y = cell.outcomes(T, F, Z, F2, rng)
        Phi = np.stack([np.ones_like(T), T, F], axis=2)               # n x r x 3
        Ms += np.einsum("nri,nrj->ij", Phi, Phi) / n
        ests[s:s + chunk] = ft.ols_batch([T, F], y)[:, 1:] @ c[1:]
        U[:, s:s + chunk] = y - np.einsum("nri,i->nr", Phi, beta)      # residuals e_i
        PhiStore.append(Phi.astype(np.float32))
    M = Ms / R
    w = np.linalg.solve(M, c)
    Phi_all = np.concatenate(PhiStore, axis=1)
    U = (Phi_all @ w.astype(np.float32)) * U                             # u_i = c' M^-1 phi_i e_i
    del Phi_all, PhiStore
    Uc = U - U.mean(1, keepdims=True)
    C = (Uc @ Uc.T) / (R - 1)                                            # n x n covariance of the influence terms
    tot = C.sum() / n ** 2
    diag = np.trace(C) / n ** 2
    A1 = sp.csr_matrix(A)
    A2 = (A1 @ A1)
    A2.setdiag(0)
    A2.eliminate_zeros()
    A2 = (A2 > 0).astype(float) - (A2.multiply(A1) > 0).astype(float)    # distance-2-only pairs
    A2 = A2.maximum(0)
    off1 = float(A1.multiply(C).sum()) / n ** 2
    off2 = float(A2.multiply(C).sum()) / n ** 2
    far = tot - diag - off1 - off2
    rows.append(dict(graph=g, dbar=e.dbar, n=n, mech=mn, beta_deg=bd, var_sim=ests.var(ddof=1), var_delta_total=tot, var_diag=diag,
                     cov_dist1=off1, cov_dist2=off2, cov_farther=far, th_var_sw=out["var_sandwich"], th_var_iid=out["var_iid"],
                     delta_over_sim=tot / ests.var(ddof=1), sim_over_sandwich=ests.var(ddof=1) / out["var_sandwich"],
                     diag_over_sandwich=diag / out["var_sandwich"], share_dist1=off1 / tot, share_dist2=off2 / tot, share_far=far / tot))
    print(g, mn, bd, f"{time.time()-t0:.0f}s", flush=True)
pd.DataFrame(rows).to_csv("results/check_dependence.csv", index=False)
