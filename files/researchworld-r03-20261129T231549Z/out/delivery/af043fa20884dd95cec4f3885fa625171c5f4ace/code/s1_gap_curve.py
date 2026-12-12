"""S1 on the common-target gap-fraction curve (story-repo#4, the E3 k-curve with S1 added).

S1 is the Bayesian greedy selector of h2_family.py (rank r by held-out likelihood, cap 8; prior N(0, I); psi and
loadings from the rank-r fit). Here it is run on the seeds, folds, targets, pool, inner folds and predictors of
common_targets.py mode "all" (seeds 0 to 4), so the global mean and the floor of common_all_s<seed>.csv apply to it
unchanged. k runs over common_targets.K_GRID (up to 80), and S1 is nested, so the k-prefix of one greedy order is used
for every k. Predictors: fa (the posterior mean, untuned) and ridge, knn, lowrank tuned by inner CV as in the curves.

  python3 s1_gap_curve.py run <seed>   writes s1_gap_s<seed>.csv (rows as common_all_s<seed>.csv, selector S1)
  python3 s1_gap_curve.py summary      writes s1_gap_curve.csv (curves, with the fa row of S1) and s1_gap_kfrac.csv
                                       (gap-fraction k for ridge, knn, lowrank): common_targets_summary.py with S1 added

Checks before the summary: the global-mean rows of this run equal those of common_all_s<seed>.csv (same folds,
targets and standardisation).
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
import common_targets_summary as cts  # noqa: E402
from common import PREDICTORS, load_block, standardise  # noqa: E402
from common_targets import K_GRID, OUT, design, per_model_rmse, tune  # noqa: E402
from h2_family import choose_rank, fa, fa_predict, fa_rows, order_s1  # noqa: E402

SEEDS = [0, 1, 2, 3, 4]
PRED = ["ridge", "knn", "lowrank"]
K_MAX = max(K_GRID)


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
        base = dict(seed=seed, fold=fold, mode="all", n_targets=len(T), n_pool=len(pool))

        def add(pred_rmse, selector, predictor, k, hp):
            for i in range(len(tm)):
                rows.append({**base, "model": tm[i], "selector": selector, "predictor": predictor, "k": k,
                             "hp": hp, "rmse": pred_rmse[i], "chosen": False})

        # global mean: the same row as common_targets.py
        add(per_model_rmse(np.zeros((len(te), len(T))), Zte, T), "none", "mean", 0, "{}")

        # S1 as in h2_family.py: rank by held-out likelihood, then the greedy order on all pool tasks
        r, _ = choose_rank(Ztr, inner)
        L, psi = fa(Ztr, r)
        order = order_s1(L, psi, pool, K=K_MAX)
        inner_orders = []
        for itr, _ in inner:
            Li, psii = fa_rows(Ztr[itr], r)
            inner_orders.append(order_s1(Li, psii, pool, K=K_MAX))
        print(f"seed {seed} fold {fold} rank r={r} orders done, {time.time() - t0:.0f}s", flush=True)

        for k in K_GRID:
            S = order[:k]
            inner_S = [o[:k] for o in inner_orders]
            pred = fa_predict(L, psi, S, Zte[:, S])[:, T]
            add(per_model_rmse(pred, Zte, T), "S1", "fa", k, "{}")
            for pname in PRED:
                hp, _ = tune(pname, Ztr, inner, inner_S, T)
                pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                add(per_model_rmse(pred, Zte, T), "S1", pname, k, str(hp))
        print(f"seed {seed} fold {fold} S1 done, {time.time() - t0:.0f}s", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/s1_gap_s{seed}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)
    return df


def summary():
    base, n_seeds = cts.load("all")
    s1 = pd.concat([pd.read_csv(f"{OUT}/s1_gap_s{s}.csv") for s in SEEDS], ignore_index=True)
    ref_m = base[base.selector == "none"].set_index(["seed", "fold", "model"]).rmse.sort_index()
    new_m = s1[s1.selector == "none"].set_index(["seed", "fold", "model"]).rmse.sort_index()
    assert np.allclose(ref_m.values, new_m.values, atol=1e-12), "global-mean rows differ"
    df = pd.concat([base, s1[s1.selector != "none"]], ignore_index=True)
    pm = cts.per_model(df, n_seeds)
    models = np.sort(pm.model.unique())
    idx = cts.boot_index(len(models))
    pm = pm.sort_values(["selector", "predictor", "k", "model"])
    n_pool = int(df.n_pool.iloc[0])
    cts.SELECTORS = ["random", "facility", "kmedoids", "pivqr", "aopt", "S1"]
    cts.PREDICTORS = ["ridge", "knn", "lowrank"]  # fa is only in S1's rows, so it has no gap fraction
    curves = cts.curve_table(pm[pm.predictor.isin(["ridge", "knn", "lowrank", "fa"])], idx, "all", n_pool)
    kf = cts.kfrac_table(pm, idx, "all")
    curves.to_csv(f"{OUT}/s1_gap_curve.csv", index=False)
    kf.to_csv(f"{OUT}/s1_gap_kfrac.csv", index=False)
    print(f"{n_seeds} seeds, {len(models)} models, pool {n_pool}")
    print(kf.round(1).to_string(index=False))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(int(sys.argv[2]))
    elif sys.argv[1] == "summary":
        summary()
    else:
        raise SystemExit(__doc__)
