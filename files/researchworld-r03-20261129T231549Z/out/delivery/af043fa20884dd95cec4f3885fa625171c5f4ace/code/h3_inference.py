"""H3 inference comparison and the H2 leverage contrast (idea-repo method_and_theory.md sec. 4, H3; experiment-repo#4 ask 2).

Same fresh outer seeds (10 to 14), outer 5-fold splits, common targets, pool, rank r and inner folds as h2_family.py, so
every row here sits beside the h2_family rows of the same fold and model. Selections:
  S1    the Bayesian greedy of h2_family.py (the proposed selector); the H3 design is run at S1;
  aopt  the run's unregularised rank-5 leverage greedy (common.order_aopt on the pool), for the leverage contrast.
Predictors (all trained on the training models only; tuned ones by the inner CV of h2_family.py):
  fa        ours (H3): Bayesian fold-in, prior N(0, I), psi from the rank-r fit; no tuning
  mean      benchmark mean (training column mean, zero on the z-scale)                       class: regression
  pair_best one-benchmark regression on the most correlated revealed task                     class: regression
  ridge     multi-output ridge, lam by inner CV                                               class: regression
  knn       kNN over training models, m by inner CV                                           class: kNN
  lowrank   rank-r fold-in on the training SVD basis (the paper's fold-in), r and lam by inner CV  class: matrix completion
  shrunk    the same fold-in with r in {1, 2, 3} and ridge-shrunk lam in {1, 10, 100}, by inner CV  class: shrunk factor
  gbm       per-target gradient boosting from the revealed tasks, 30 shallow trees, fixed (not tuned; declared)  class: GBM
Not run (declared in the paper, not here): mixture / kNN-residual imputers, the adaptive policy, and a non-negative factor
estimator; the shrunk class stands in for the non-negative/shrunk factor row.

Per predictor the history-only error is recorded (inner-CV RMSE on the targets, at the chosen hyperparameters or, for
untuned predictors, at the inner folds), so the best rival of each class can be chosen by history alone.

Per row (fold, model, selector, predictor, k): rmse over the targets (z scale), spearman across the targets, pairwise
accuracy of "which history models does the new model beat" over (target, history model) pairs, inner_rmse, hp, r.
Self-check: the S1 rows for fa and ridge are compared with h2_family_s<seed>.csv (same folds, same code path).

Writes /hutian/work/results/h3_s<seed>.csv. Usage: python3 h3_inference.py <seed>
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_block, predict_knn, predict_pair_best, predict_ridge, predict_lowrank, rmse, spearman, standardise  # noqa: E402,E501
from common_targets import design, order_pool, per_model_rmse  # noqa: E402
from h2_family import K_H2, R_MAX, choose_rank, fa, fa_predict, fa_rows, order_s1  # noqa: E402

OUT = "/hutian/work/results"
K_MAX = max(K_H2)
GBM_TREES = 30
CLASS = {"mean": "regression", "pair_best": "regression", "ridge": "regression", "knn": "kNN",
         "lowrank": "matrix completion", "shrunk": "shrunk factor", "gbm": "GBM"}


def predict_mean(Ztr, S, zS, **_):
    return np.zeros((zS.shape[0], Ztr.shape[1]))


def predict_gbm(Ztr, S, zS, cols, **_):
    """Each target in cols regressed on the revealed tasks by a shallow gradient-boosted ensemble (fixed settings)."""
    out = np.zeros((zS.shape[0], Ztr.shape[1]))
    for j in cols:
        m = GradientBoostingRegressor(n_estimators=GBM_TREES, max_depth=2, learning_rate=0.1, random_state=0)
        m.fit(Ztr[:, S], Ztr[:, j])
        out[:, j] = m.predict(zS)
    return out


GRID = {
    "mean": (predict_mean, {}),
    "pair_best": (predict_pair_best, {}),
    "ridge": (predict_ridge, {"lam": [0.1, 1.0, 10.0]}),
    "knn": (predict_knn, {"m": [3, 5, 10]}),
    "lowrank": (predict_lowrank, {"r": [1, 2, 3, 5, 8], "lam": [1e-3, 1e-1, 1.0]}),
    "shrunk": (predict_lowrank, {"r": [1, 2, 3], "lam": [1.0, 10.0, 100.0]}),
    "gbm": (predict_gbm, {}),
}


def grid_of(name):
    fn, grid = GRID[name]
    keys = list(grid)
    if not keys:
        return fn, [{}]
    import itertools
    return fn, [dict(zip(keys, v)) for v in itertools.product(*[grid[k] for k in keys])]


def pairwise_acc(pred, Zte, Ztr, T):
    """Per test model: share of (target, history model) pairs where the prediction and the measured score agree on
    whether the test model beats the history model."""
    H = Ztr[:, T][None, :, :]
    said = pred[:, T][:, None, :] > H
    truth = Zte[:, T][:, None, :] > H
    return (said == truth).mean(axis=(1, 2))


def row_metrics(pred_full, Zte, Ztr, T):
    pred = pred_full[:, T]
    rm = per_model_rmse(pred, Zte, T)
    sp = np.array([spearman(pred[i], Zte[i, T]) for i in range(len(pred))])
    pa = pairwise_acc(pred_full, Zte, Ztr, T)
    return rm, sp, pa


def tuned_pred(name, Ztr, S, zS, inner, inner_S, T):
    """Outer prediction at the hyperparameters chosen by inner CV; returns (prediction, chosen hp, inner RMSE)."""
    fn, hps = grid_of(name)
    best = (None, np.inf)
    for hp in hps:
        errs = []
        for (itr, ite), S_i in zip(inner, inner_S):
            Zo = Ztr[ite]
            pred = fn(Ztr[itr], S_i, Zo[:, S_i], **_fit_args(name, hp, T))[:, T]
            errs.append(rmse(pred, Zo[:, T]))
        e = float(np.mean(errs))
        if e < best[1]:
            best = (hp, e)
    hp, e = best
    return fn(Ztr, S, zS, **_fit_args(name, hp, T)), hp, e


def _fit_args(name, hp, T):
    """Predictor arguments: GBM is fitted only on the targets T (the others are not evaluated)."""
    return {**hp, "cols": T} if name == "gbm" else hp


def fa_inner_rmse(Ztr, r, inner, inner_S, T):
    errs = []
    for (itr, ite), S_i in zip(inner, inner_S):
        Zt, Zh, _, _ = standardise(Ztr[itr], Ztr[ite])
        L, psi = fa(Zt, r)
        errs.append(rmse(fa_predict(L, psi, S_i, Zh[:, S_i])[:, T], Zh[:, T]))
    return float(np.mean(errs))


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
        base = dict(seed=seed, fold=fold)

        r, _ = choose_rank(Ztr, inner)
        L, psi = fa(Ztr, r)
        rng = np.random.default_rng([seed, fold, 4])
        orders = {"S1": order_s1(L, psi, pool), "aopt": order_pool("aopt", Ztr, pool, rng)}
        inner_orders = {"S1": [], "aopt": []}
        for itr, _ in inner:
            Li, psii = fa_rows(Ztr[itr], r)
            inner_orders["S1"].append(order_s1(Li, psii, pool))
            inner_orders["aopt"].append(order_pool("aopt", Ztr[itr], pool, rng))
        print(f"seed {seed} fold {fold} r={r} orders done, {time.time() - t0:.0f}s", flush=True)

        def add(full, sel, pname, k, hp, inner_rmse):
            rm, sp, pa = row_metrics(full, Zte, Ztr, T)
            for i in range(len(tm)):
                rows.append({**base, "r": r, "model": tm[i], "selector": sel, "predictor": pname, "k": k,
                             "rmse": rm[i], "spearman": sp[i], "pair_acc": pa[i], "inner_rmse": inner_rmse,
                             "hp": str(hp)})

        for sel in ["S1", "aopt"]:
            for k in K_H2:
                S = orders[sel][:k]
                inner_S = [o[:k] for o in inner_orders[sel]]
                # ours
                full = fa_predict(L, psi, S, Zte[:, S])
                add(full, sel, "fa", k, {}, fa_inner_rmse(Ztr, r, inner, inner_S, T))
                for pname in GRID:
                    full, hp, e = tuned_pred(pname, Ztr, S, Zte[:, S], inner, inner_S, T)
                    add(full, sel, pname, k, hp, e)
            print(f"seed {seed} fold {fold} sel {sel} done, {time.time() - t0:.0f}s", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/h3_s{seed}.csv", index=False)
    check(df, seed)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)


def check(df, seed):
    """S1 rows of fa and ridge against the h2_family run of the same folds and models (same code path)."""
    ref = pd.read_csv(f"{OUT}/h2_family_s{seed}.csv")
    for pname in ["fa", "ridge"]:
        a = df[(df.selector == "S1") & (df.predictor == pname)].sort_values(["fold", "model", "k"])
        b = ref[(ref.selector == "S1") & (ref.predictor == pname)].sort_values(["fold", "model", "k"])
        d = np.max(np.abs(a.rmse.values - b.rmse.values))
        print(f"check seed {seed} S1 {pname} against h2_family: max abs difference {d:.2e}", flush=True)


if __name__ == "__main__":
    run(int(sys.argv[1]))
