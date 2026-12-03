"""H2 confirmatory family (idea-repo method_and_theory.md sec. 2, 2b and 4; idea-repo#5 step 2).

Fresh outer seeds (10 to 14, not used by any earlier run), 5-fold outer splits over the dense block, common targets as in
common_targets.py mode "all" (40 targets per fold, pool = the other 148 tasks), 100 random draws per fold, k in
{1, 2, 3, 5, 8, 12, 20}. Hyperparameters of ridge and kNN by inner CV over training models, as in common_targets.py.

Selectors, chosen from training models only (the candidate pool excludes the targets; the weights of S1 use all tasks):
  S1 fa_aopt: Bayesian greedy gain of section 2, prior N(0, I), psi_j and loadings from the rank-r fit, W = L'L over all
     tasks, candidates from the pool.
  S2 hist_cv: greedy forward selection of the pool task whose addition most lowers the 5-fold-over-history error of the
     fold-in pipeline (fit and psi refit inside each fold on the inner-training models; error on the remaining pool
     tasks of the held-out inner models); final order from all training models.
  S3 hybrid (exploratory, not in the Holm family): S1 for the first r picks, then S2.
  facility and kmedoids: as in common_targets.py. random: 100 draws, each with its own tuned ridge and kNN.
Predictors: fa (posterior mean with prior N(0, I) and psi, no tuning), ridge and knn (inner CV).
Rank r: once per outer fold, r in 1..8 by held-out Gaussian log-likelihood over the inner splits; used by fa, S1, S2, S3.
The fa pipeline uses all 188 task columns of the training models for the fit (the predictor needs the target loadings);
the selectors see the target columns only through training models, never through test models.

Writes /hutian/work/results/h2_family_s<seed>.csv (one row per fold, model, selector, predictor, k).
Usage: python3 h2_family.py <seed>
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_block, standardise  # noqa: E402
from common_targets import design, order_pool, per_model_rmse, pick, tune  # noqa: E402

OUT = "/hutian/work/results"
K_H2 = (1, 2, 3, 5, 8, 12, 20)
K_MAX = max(K_H2)
R_MAX = 8
N_DRAWS = 100
PRED_TUNED = ["ridge", "knn"]
SEL_GREEDY = ["S1", "S2", "S3"]
SEL_OTHER = ["facility", "kmedoids"]


# ---------- Bayesian fold-in (pilot scaling, idea-role pilot_selectors.py) ----------

def fa(Z, r):
    """PPCA-style fit of standardised rows Z: loadings L (N x r), per-task noise psi (floor 0.05)."""
    M = Z.shape[0]
    U, s, Vt = np.linalg.svd(Z, full_matrices=False)
    V = Vt[:r].T
    lam = s[:r] ** 2 / M
    resid = Z - (U[:, :r] * s[:r]) @ Vt[:r]
    psi = np.maximum((resid ** 2).sum(0) / max(M - r, 1), 0.05)
    s2 = psi.mean()
    L = V * np.sqrt(np.maximum(lam - s2, 1e-3))
    return L, psi


def fa_rows(Zrows, r):
    """fa on rows standardised by their own mean and sd (for inner-training rows)."""
    Zn, _, _, _ = standardise(Zrows, Zrows)
    return fa(Zn, r)


def post(L, psi, S):
    """Posterior precision inverse P_S = (I + L_S' psi_S^-1 L_S)^-1 (prior N(0, I) on the factors)."""
    LS = L[S]
    return np.linalg.inv(np.eye(L.shape[1]) + (LS / psi[S][:, None]).T @ LS)


def fa_predict(L, psi, S, y):
    """Posterior mean of the factors from the revealed tasks S (rows of y, standardised), predicted for all tasks."""
    P = post(L, psi, S)
    z = (y / psi[S]) @ L[S] @ P
    return z @ L.T


def heldout_loglik(L, psi, Zh):
    """Mean over rows of the Gaussian log-likelihood (constants dropped) under Sigma = L L' + diag(psi)."""
    C = L @ L.T + np.diag(psi)
    _, logdet = np.linalg.slogdet(C)
    sol = np.linalg.solve(C, Zh.T)
    q = np.einsum("ij,ji->i", Zh, sol)
    return float(-0.5 * np.mean(logdet + q))


def choose_rank(Ztr, inner):
    """Rank r in 1..R_MAX by mean held-out log-likelihood over the inner splits (training models only)."""
    scores = {}
    for r in range(1, R_MAX + 1):
        ll = []
        for itr, ite in inner:
            Zt, Zh, _, _ = standardise(Ztr[itr], Ztr[ite])
            L, psi = fa(Zt, r)
            ll.append(heldout_loglik(L, psi, Zh))
        scores[r] = float(np.mean(ll))
    return max(scores, key=scores.get), scores


def inner_fits(Ztr, r, seed):
    """Fits of the fold-in pipeline on 5 inner folds of the training models: (L, psi, standardised held-out rows)."""
    fits = []
    for itr, ite in KFold(n_splits=5, shuffle=True, random_state=seed).split(Ztr):
        Zt, Zh, _, _ = standardise(Ztr[itr], Ztr[ite])
        L, psi = fa(Zt, r)
        fits.append((L, psi, Zh))
    return fits


# ---------- selectors ----------

def order_s1(L, psi, pool, K=K_MAX):
    """S1: Bayesian greedy of section 2; gain l_j' P W P l_j / (psi_j + l_j' P l_j), W = L'L over all tasks."""
    W = L.T @ L
    P = np.eye(L.shape[1])
    S = []
    for _ in range(K):
        best, bv = None, -np.inf
        for j in pool:
            if j in S:
                continue
            l = L[j]
            Pl = P @ l
            g = (Pl @ W @ Pl) / (psi[j] + l @ Pl)
            if g > bv:
                best, bv = j, g
        S.append(best)
        P = post(L, psi, S)
    return np.array(S)


def order_s2(pool, fits, K=K_MAX, prefix=()):
    """S2: greedy forward selection on the inner-fold error of the fold-in pipeline, error on the remaining pool tasks."""
    S = list(prefix)
    while len(S) < K:
        best, bv = None, np.inf
        for j in pool:
            if j in S:
                continue
            T = S + [j]
            rem = np.setdiff1d(pool, T)
            err = 0.0
            for L, psi, Zh in fits:
                pred = fa_predict(L, psi, T, Zh[:, T])
                err += np.mean((pred[:, rem] - Zh[:, rem]) ** 2)
            if err < bv:
                best, bv = j, err
        S.append(best)
    return np.array(S)


def order_s3(pool, L, psi, r, fits):
    """S3 (exploratory): S1 for the first r picks, then S2 from that prefix."""
    s1 = order_s1(L, psi, pool, K=r)
    return order_s2(pool, fits, prefix=s1)


# ---------- run ----------

def run(seed):
    block, families = load_block(min_models=100)
    Y = block.values
    models = block.index.values
    fam = families.reindex(block.columns).values
    N = Y.shape[1]
    rows = []
    t0 = time.time()
    outer = KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)
    for fold, (tr, te) in enumerate(outer):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", fam, N, np.random.default_rng([seed, fold, 3]))
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        tm = models[te]
        base = dict(seed=seed, fold=fold, n_targets=len(T), n_pool=len(pool))

        r, rscores = choose_rank(Ztr, inner)
        print(f"seed {seed} fold {fold} rank scores " + " ".join(f"r{k}={v:.1f}" for k, v in rscores.items())
              + f" -> r={r}", flush=True)
        L, psi = fa(Ztr, r)

        # outer orders and inner orders (same inner folds as the other runs)
        rng = np.random.default_rng([seed, fold, 4])
        fits_outer = inner_fits(Ztr, r, seed + 200)
        orders = {
            "S1": order_s1(L, psi, pool),
            "S2": order_s2(pool, fits_outer),
            "facility": order_pool("facility", Ztr, pool, rng),
        }
        orders["S3"] = order_s3(pool, L, psi, r, fits_outer)
        inner_orders = {sel: [] for sel in SEL_GREEDY + ["facility"]}
        for itr, _ in inner:
            Li, psii = fa_rows(Ztr[itr], r)
            fits_i = inner_fits(Ztr[itr], r, seed + 201)
            inner_orders["S1"].append(order_s1(Li, psii, pool))
            inner_orders["S2"].append(order_s2(pool, fits_i))
            inner_orders["S3"].append(order_s3(pool, Li, psii, r, fits_i))
            inner_orders["facility"].append(order_pool("facility", Ztr[itr], pool, rng))
        print(f"seed {seed} fold {fold} orders done, {time.time() - t0:.0f}s", flush=True)

        def add(pred_rmse, selector, predictor, k, hp):
            for i in range(len(tm)):
                rows.append({**base, "model": tm[i], "selector": selector, "predictor": predictor, "k": k,
                             "hp": hp, "rmse": pred_rmse[i], "r": r})

        # selectors on their k-prefixes
        for sel in SEL_GREEDY + ["facility", "kmedoids"]:
            for k in K_H2:
                if sel == "kmedoids":
                    S = pick(sel, Ztr, pool, k, rng)
                    inner_S = [pick(sel, Ztr[itr], pool, k, rng) for itr, _ in inner]
                else:
                    S = orders[sel][:k]
                    inner_S = [o[:k] for o in inner_orders[sel]]
                pred = fa_predict(L, psi, S, Zte[:, S])[:, T]
                add(per_model_rmse(pred, Zte, T), sel, "fa", k, "{}")
                for pname in PRED_TUNED:
                    hp, _ = tune(pname, Ztr, inner, inner_S, T)
                    pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                    add(per_model_rmse(pred, Zte, T), sel, pname, k, str(hp))
            print(f"seed {seed} fold {fold} sel {sel} done, {time.time() - t0:.0f}s", flush=True)

        # random reference: N_DRAWS draws, each with its own inner-CV hyperparameters (as common_targets.py)
        for d in range(N_DRAWS):
            rd = np.random.default_rng([seed, fold, 5, d])
            order_d = order_pool("random", Ztr, pool, rd)
            inner_d = [order_pool("random", Ztr[itr], pool, rd) for itr, _ in inner]
            for k in K_H2:
                S = order_d[:k]
                inner_S = [o[:k] for o in inner_d]
                pred = fa_predict(L, psi, S, Zte[:, S])[:, T]
                add(per_model_rmse(pred, Zte, T), f"random_d{d}", "fa", k, "{}")
                for pname in PRED_TUNED:
                    hp, _ = tune(pname, Ztr, inner, inner_S, T)
                    pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                    add(per_model_rmse(pred, Zte, T), f"random_d{d}", pname, k, str(hp))
        print(f"seed {seed} fold {fold} random done, {time.time() - t0:.0f}s", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/h2_family_s{seed}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    run(int(sys.argv[1]))
