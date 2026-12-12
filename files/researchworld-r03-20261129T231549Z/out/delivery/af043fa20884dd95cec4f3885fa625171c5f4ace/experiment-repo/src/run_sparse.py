"""Sparse-history protocol: the training matrix has missing cells; test rows stay complete.

Missing rates rho in {0, 0.3, 0.6} are imposed at random on the TRAINING models only (test models and
their ground truth are untouched). Selection orderings use the training matrix with missing cells
set to the training mean (z = 0), a stated choice. Predictor: rank-r ALS on observed training cells
(lowrank_missing), fold-in on the revealed tasks. ALS fits do not depend on S, so they are cached per
(fold, rho, rank, penalty) and reused across selectors and k.

Random draws: with n_random > 1, each fold also scores n_random - 1 further random selections, labelled
random_d<j>, with their own generator (as in run_protocol.py); the other rows do not change.

Output: CSV in /hutian/work/results, one row per (seed, fold, rho, selector, k, r, lam, model), and
pertask_<tag>_s<seed>.npz with the squared error of every unrevealed task (NaN at revealed tasks).
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import SELECTORS, als_fit, load_block, rmse, select_kmedoids, spearman, standardise  # noqa: E402

RHOS = [0.0, 0.3, 0.6]
K_GRID = [2, 5, 10, 20, 40]
SELECTOR_NAMES = ["random", "facility", "pivqr", "aopt", "kmedoids"]
R_GRID = [2, 3, 5, 8]
LAM_GRID = [0.1, 1.0]
OUT = "/hutian/work/results"


def mask_cells(Z, rho, rng):
    if rho == 0:
        return Z.copy()
    Zm = Z.copy()
    drop = rng.random(Z.shape) < rho
    Zm[drop] = np.nan
    return Zm


def foldin(V, S, zS, lam):
    r = V.shape[1]
    VS = V[S]
    c = np.linalg.solve(VS.T @ VS + lam * np.eye(r), VS.T @ zS.T)
    return (V @ c).T


def choose_and_score(label, rho, fits, inner_masked, S_outer, S_inner, k, N, Zte, seed, fold, models_te, store):
    """Rows for one revealed set: rank and penalty tuned by inner CV, then scored on the held-out models.

    S_inner(ii, k) gives the revealed set for inner fold ii; S_outer is the revealed set for the held-out models.
    """
    mask = np.ones(N, bool)
    mask[S_outer] = False
    best, best_err = None, np.inf
    for r in R_GRID:
        for lam in LAM_GRID:
            errs = []
            for ii, (itr, ite, Zi, Zo) in enumerate(inner_masked):
                Si = S_inner(ii, k)
                pred = foldin(fits[(ii, r, lam)], Si, Zo[:, Si], lam)
                mi = np.ones(N, bool)
                mi[Si] = False
                errs.append(rmse(pred[:, mi], Zo[:, mi]))
            e = float(np.mean(errs))
            if e < best_err:
                best_err, best = e, (r, lam)
    r, lam = best
    pred = foldin(fits[("outer", r, lam)], S_outer, Zte[:, S_outer], lam)
    rows = []
    for i in range(len(models_te)):
        rows.append((seed, fold, rho, label, k, r, lam, "lowrank_missing", models_te[i],
                     rmse(pred[i, mask], Zte[i, mask]), spearman(pred[i, mask], Zte[i, mask]), int(mask.sum())))
    e2 = (pred - Zte) ** 2
    e2[:, ~mask] = np.nan
    store[f"rho{rho}_{label}_k{k}"] = e2.astype(np.float32)
    store[f"rho{rho}_{label}_k{k}_S"] = np.asarray(S_outer, dtype=np.int64)
    return rows


def run(seeds, tag="sparse", n_random=1):
    B, _ = load_block(min_models=100)
    Y = B.values
    models = B.index.values
    N = Y.shape[1]
    rows = []
    t0 = time.time()
    for seed in seeds:
        rng = np.random.default_rng(seed)
        pertask = {}
        for fold, (tr, te) in enumerate(KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)):
            store = {}
            rng_extra = np.random.default_rng([seed, fold, 1])
            Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
            inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
            for rho in RHOS:
                Zm = mask_cells(Ztr, rho, rng)
                Zzero = np.where(np.isnan(Zm), 0.0, Zm)
                # ALS fits, outer and inner, cached: independent of the revealed set
                fits = {}
                for r in R_GRID:
                    for lam in LAM_GRID:
                        fits[("outer", r, lam)] = als_fit(Zm, r, lam=lam, seed=seed)[0]
                inner_masked = []
                for itr, ite in inner:
                    Zi = mask_cells(Ztr[itr], rho, rng) if rho else Ztr[itr]
                    inner_masked.append((itr, ite, Zi, Ztr[ite]))
                    for r in R_GRID:
                        for lam in LAM_GRID:
                            fits[(len(inner_masked) - 1, r, lam)] = als_fit(Zi, r, lam=lam, seed=seed)[0]
                orders = {}
                for sel in SELECTOR_NAMES:
                    if sel != "kmedoids":
                        orders[sel] = SELECTORS[sel](Zzero, rng=rng)
                        orders[(sel, "inner")] = [SELECTORS[sel](np.where(np.isnan(z[2]), 0.0, z[2]), rng=rng)
                                                  for z in inner_masked]
                for sel in SELECTOR_NAMES:
                    for k in K_GRID:
                        if sel == "kmedoids":
                            S = select_kmedoids(Zzero, k, rng)
                            S_inner = lambda ii, k: select_kmedoids(np.where(np.isnan(inner_masked[ii][2]), 0,
                                                                             inner_masked[ii][2]),
                                                                    k, np.random.default_rng(ii))
                        else:
                            S = orders[sel][:k]
                            S_inner = lambda ii, k, sel=sel: orders[(sel, "inner")][ii][:k]
                        rows += choose_and_score(sel, rho, fits, inner_masked, S, S_inner, k, N, Zte, seed, fold,
                                                 models[te], store)
                    print(f"seed {seed} fold {fold} rho {rho} sel {sel} done, {time.time() - t0:.0f}s", flush=True)
                # further random draws on the same masked matrix, with their own generator
                for d in range(1, n_random):
                    order_d = SELECTORS["random"](Zzero, rng=rng_extra)
                    inner_d = [SELECTORS["random"](np.where(np.isnan(z[2]), 0.0, z[2]), rng=rng_extra)
                               for z in inner_masked]
                    for k in K_GRID:
                        rows += choose_and_score(f"random_d{d}", rho, fits, inner_masked, order_d[:k],
                                                 lambda ii, k, inner_d=inner_d: inner_d[ii][:k], k, N, Zte, seed,
                                                 fold, models[te], store)
                    print(f"seed {seed} fold {fold} rho {rho} random draw {d} done, {time.time() - t0:.0f}s",
                          flush=True)
            store["models"] = np.asarray(models[te]).astype(str)
            pertask.update({f"f{fold}_{key}": val for key, val in store.items()})
        np.savez_compressed(f"{OUT}/pertask_{tag}_s{seed}.npz", **pertask)
    df = pd.DataFrame(rows, columns=["seed", "fold", "rho", "selector", "k", "r", "lam", "predictor",
                                     "model", "rmse_z", "spearman", "n_eval"])
    df.to_csv(f"{OUT}/sparse_{tag}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s")


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]
    tag = sys.argv[2] if len(sys.argv) > 2 else "sparse"
    n_random = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    run(seeds, tag=tag, n_random=n_random)
