"""E8: coverage of the model-based and split-conformal intervals, and the chosen k against the first-reaching k.

Folds, targets T (mode all) and candidate pools as in common_targets.py. The predictor is the rank-R least-squares
fold-in (predict_lowrank with r = R, lam = 1e-9, no tuning), the one the closed form describes. Intervals are for each
unrevealed target j of a held-out model, at nominal 90% (alpha = 0.1).

Model-based interval: yhat_j +- z * sqrt(var_j), var_j = sigma^2 (1 + lev_j) + bias_j + B(M), with sigma^2, ell and
B(M) from the training fold alone (fit_history; B from basis_closed_form), lev_j = v_j'(V_S'V_S)^+ v_j and bias_j
from the unresolved-error term of forecast_dense.py, per target. z = 1.6449.

Split-conformal interval: yhat_j +- q, q = the ceil((n+1)(1 - alpha))/n empirical quantile of |residual| on calibration
cells, where the calibration cells are the targets of the inner-held-out training models, predicted with the fold-in
from the inner-training models with the selection made on the inner-training models (no held-out model enters).

Stopping rule (tolerance TAU = 0.6 in z units, fixed before the run; the RMSE over targets of a selector's curve):
- model-based: k_hat = smallest k with sqrt(mean_j var_j) <= TAU;
- conformal: k_hat = smallest k with the calibration RMSE <= TAU;
- first-reaching k: smallest k with the held-out RMSE over targets (pooled over the fold's held-out models) <= TAU.
Only the first two use training data.

Writes /hutian/work/results/coverage_s<seed>_<split>.csv (coverage per held-out model, selector, k),
width_s<seed>_<split>.csv (widths, q and RMSE estimates per fold, selector, k) and stop_s<seed>_<split>.csv (k_hat and
first-reaching k per fold and selector).
Split `group`: folds keep every model organisation (the part of the model name before "__") on one side of the split.

Usage: python3 coverage_stop.py <seed> <kfold|time|group>
"""

import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import SELECTORS, load_block, order_aopt, predict_lowrank, select_kmedoids, standardise  # noqa: E402
from common_targets import K_GRID, design  # noqa: E402
from forecast_dense import R, fit_history  # noqa: E402
from e1_grid import basis_closed_form  # noqa: E402
from run_protocol import group_folds, temporal_split  # noqa: E402

OUT = "/hutian/work/results"
ALPHA = 0.1
Z90 = 1.6448536
TAU = 0.6
SEL = ["facility", "kmedoids", "pivqr", "aopt", "random"]


def per_task_var(V, S, sig2, ell, B):
    """Model-based variance of each task given the revealed set S: sigma^2 (1 + lev_j) + bias_j + B(M)."""
    VS = V[S]
    G = VS.T @ VS
    Gp = np.linalg.pinv(G)
    I_P = np.eye(V.shape[1]) - Gp @ G
    lev = np.einsum("jr,rs,js->j", V, Gp, V)
    bias = np.einsum("jr,rs,st,tu,ju->j", V, I_P, np.diag(ell), I_P.T, V)
    return sig2 * (1 + lev) + bias + B


def selector_orders(Z, pool, rng):
    """Nested orderings of the candidate pool on training matrix Z; kmedoids is recomputed for each k."""
    return {
        "facility": pool[SELECTORS["facility"](Z[:, pool], rng=rng)],
        "pivqr": pool[SELECTORS["pivqr"](Z[:, pool], r=R, rng=rng)],
        "aopt": pool[order_aopt(Z[:, pool], r=R)],
        "random": pool[rng.permutation(len(pool))],
    }


def revealed(sel, Z, pool, k, orders, rng):
    if sel == "kmedoids":
        return pool[select_kmedoids(Z[:, pool], k, rng)]
    return orders[sel][:k]


def first_at(curve, tau):
    ok = [k for k, v in curve if v <= tau]
    return min(ok) if ok else np.nan


def run(seed, split):
    block, families = load_block(min_models=100)
    Y = block.values
    models = block.index.values
    N = Y.shape[1]
    fam = families.reindex(block.columns).values
    if split == "time":
        outer = temporal_split(models)
    elif split == "group":
        orgs = np.array([m.split("__")[0] for m in models])
        outer = group_folds(orgs, seed)
    else:
        outer = KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)
    cov_rows, cov_w, stop_rows = [], [], []
    for fold, (tr, te) in enumerate(outer):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", fam, N, np.random.default_rng([seed, fold, 3]))
        M = len(tr)
        _, _, _, V, _, sig2, ell, _ = fit_history(Y[tr])
        B = basis_closed_form(np.sqrt(ell), N, M, np.sqrt(sig2))
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        rng = np.random.default_rng([seed, fold, 4])
        orders = selector_orders(Ztr, pool, rng)
        inner_orders = [selector_orders(Ztr[itr], pool, rng) for itr, _ in inner]
        curves = {}
        for sel in SEL:
            curves[sel] = {"held": [], "model": [], "cal": []}
            for k in K_GRID:
                S = revealed(sel, Ztr, pool, k, orders, rng)
                pred = predict_lowrank(Ztr, S, Zte[:, S], r=R, lam=1e-9)[:, T]
                err = np.abs(pred - Zte[:, T])
                var = per_task_var(V, S, sig2, ell, B)[T]
                cal = []
                for i, (itr, ite) in enumerate(inner):
                    Si = revealed(sel, Ztr[itr], pool, k, inner_orders[i], rng)
                    p = predict_lowrank(Ztr[itr], Si, Ztr[ite][:, Si], r=R, lam=1e-9)[:, T]
                    cal.append((p - Ztr[ite][:, T]).ravel())
                cal = np.concatenate(cal)
                n = len(cal)
                q = float(np.quantile(np.abs(cal), min(1.0, np.ceil((n + 1) * (1 - ALPHA)) / n)))
                held_rmse = float(np.sqrt(np.mean(err ** 2)))
                model_rmse = float(np.sqrt(np.mean(var)))
                cal_rmse = float(np.sqrt(np.mean(cal ** 2)))
                cov_m = np.mean(err <= Z90 * np.sqrt(var), axis=1)
                cov_c = np.mean(err <= q, axis=1)
                for i in range(len(te)):
                    cov_rows.append((seed, split, fold, models[te[i]], sel, k, len(T), cov_m[i], cov_c[i]))
                cov_w.append((seed, split, fold, sel, k, Z90 * 2 * float(np.mean(np.sqrt(var))), 2 * q, q,
                              held_rmse, model_rmse, cal_rmse))
                curves[sel]["held"].append((k, held_rmse))
                curves[sel]["model"].append((k, model_rmse))
                curves[sel]["cal"].append((k, cal_rmse))
            stop_rows.append((seed, split, fold, sel, first_at(curves[sel]["model"], TAU),
                              first_at(curves[sel]["cal"], TAU), first_at(curves[sel]["held"], TAU)))
        print(f"seed {seed} {split} fold {fold} done", flush=True)
    tag = f"s{seed}_{split}"
    pd.DataFrame(cov_rows, columns=["seed", "split", "fold", "model", "selector", "k", "n_targets",
                                    "coverage_model", "coverage_conformal"]).to_csv(f"{OUT}/coverage_{tag}.csv", index=False)
    pd.DataFrame(cov_w, columns=["seed", "split", "fold", "selector", "k", "width_model", "width_conformal",
                                 "q_conformal", "held_rmse", "model_rmse", "cal_rmse"]).to_csv(
        f"{OUT}/width_{tag}.csv", index=False)
    pd.DataFrame(stop_rows, columns=["seed", "split", "fold", "selector", "k_hat_model", "k_hat_conformal",
                                     "k_first"]).to_csv(f"{OUT}/stop_{tag}.csv", index=False)


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 0, sys.argv[2] if len(sys.argv) > 2 else "kfold")
