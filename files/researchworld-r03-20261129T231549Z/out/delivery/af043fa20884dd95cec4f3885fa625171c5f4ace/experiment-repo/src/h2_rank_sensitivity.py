"""Sensitivity of the H2 claims to the rank r: S1 and S2 at a fixed rank, with fa, ridge and knn, on the H2 family folds.

The H2 family chose r by held-out likelihood, which reached the cap of 8 in 24 of 25 outer folds (h2_family.py). This
script reruns S1 and S2 on the same seeds, folds, targets and pool at fixed r in {3, 5}: the fold-in fit, the orders and
the inner orders used for tuning are rebuilt at that r, the predictors are tuned by the same inner CV as h2_family.py,
and the random and facility references are the ones already in h2_family_s<seed>.csv (identical folds and targets, so
the comparisons are paired over models as in h2_family_summary.py). S3 and k-medoids are not rerun.

Writes /hutian/work/results/h2_rsens_s<seed>.csv (one row per fold, model, selector, predictor, k).
Usage: python3 h2_rank_sensitivity.py <seed>
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_block, standardise  # noqa: E402
from common_targets import design, per_model_rmse, tune  # noqa: E402
from h2_family import K_H2, PRED_TUNED, fa, fa_predict, fa_rows, inner_fits, order_s1, order_s2  # noqa: E402

OUT = "/hutian/work/results"
R_FIXED = (3, 5)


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
        for r in R_FIXED:
            L, psi = fa(Ztr, r)
            orders = {"S1": order_s1(L, psi, pool), "S2": order_s2(pool, inner_fits(Ztr, r, seed + 200))}
            inner_orders = {"S1": [], "S2": []}
            for itr, _ in inner:
                Li, psii = fa_rows(Ztr[itr], r)
                fits_i = inner_fits(Ztr[itr], r, seed + 201)
                inner_orders["S1"].append(order_s1(Li, psii, pool))
                inner_orders["S2"].append(order_s2(pool, fits_i))
            for sel in orders:
                for k in K_H2:
                    S = orders[sel][:k]
                    inner_S = [o[:k] for o in inner_orders[sel]]
                    preds = {"fa": fa_predict(L, psi, S, Zte[:, S])[:, T]}
                    for pname in PRED_TUNED:
                        hp, _ = tune(pname, Ztr, inner, inner_S, T)
                        preds[pname] = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                    for pname, pred in preds.items():
                        err = per_model_rmse(pred, Zte, T)
                        for i in range(len(tm)):
                            rows.append({"seed": seed, "fold": fold, "model": tm[i], "selector": f"{sel}_r{r}",
                                         "predictor": pname, "k": k, "r": r, "rmse": err[i]})
            print(f"seed {seed} fold {fold} r {r} done, {time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(f"{OUT}/h2_rsens_s{seed}.csv", index=False)
    print("rows", len(rows), "wall", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    run(int(sys.argv[1]))
