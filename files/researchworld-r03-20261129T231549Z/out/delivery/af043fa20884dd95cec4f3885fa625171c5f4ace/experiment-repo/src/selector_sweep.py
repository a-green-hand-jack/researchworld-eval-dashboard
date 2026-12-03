"""H2c: sweep of the rank r of the run's A-optimal and pivoted-QR selectors (idea-repo round 4, its #5, step 1).

The run's order_aopt and order_pivqr take the basis rank r (default 5). Here r in {2, 3, 5, 8} is swept on the same
common-target design as common_targets.py, mode "all": same outer folds, same targets, same candidate pool, same inner
folds, same predictors (ridge, knn, lowrank) with inner-CV tuning and the same k grid. The random reference is not
recomputed: it is the random rows of common_all_s<seed>.csv, drawn from the same design.

Check: the r = 5 rows are recomputed and must equal the stored aopt and pivqr rows of common_all_s<seed>.csv
(printed as the max absolute difference; the script stops if it is above 1e-9).

Usage: python3 selector_sweep.py <seed>
Writes /hutian/work/results/common_sweep_s<seed>.csv (one row per fold, model, selector, predictor, k).
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_block, order_aopt, order_pivqr, standardise  # noqa: E402
from common_targets import K_GRID, PRED, design, per_model_rmse, tune  # noqa: E402

OUT = "/hutian/work/results"
R_VALUES = (2, 3, 5, 8)
ORDERS = {"aopt": order_aopt, "pivqr": order_pivqr}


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

        for sel, fn in ORDERS.items():
            for r in R_VALUES:
                name = f"{sel}_r{r}"
                order = pool[fn(Ztr[:, pool], r=r)]
                inner_orders = [pool[fn(Ztr[itr][:, pool], r=r)] for itr, _ in inner]
                for k in K_GRID:
                    S = order[:k]
                    inner_S = [o[:k] for o in inner_orders]
                    for pname in PRED:
                        hp, _ = tune(pname, Ztr, inner, inner_S, T)
                        pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                        err = per_model_rmse(pred, Zte, T)
                        for i in range(len(tm)):
                            rows.append({**base, "model": tm[i], "selector": name, "predictor": pname, "k": k,
                                         "hp": str(hp), "rmse": err[i], "chosen": False})
                print(f"seed {seed} fold {fold} {name} done, {time.time() - t0:.0f}s", flush=True)

    df = pd.DataFrame(rows)
    ref = pd.read_csv(f"{OUT}/common_all_s{seed}.csv")
    for sel in ORDERS:
        mine = df[df.selector == f"{sel}_r5"].sort_values(["fold", "model", "predictor", "k"])
        theirs = ref[ref.selector == sel].sort_values(["fold", "model", "predictor", "k"])
        assert len(mine) == len(theirs), (sel, len(mine), len(theirs))
        diff = np.max(np.abs(mine.rmse.values - theirs.rmse.values))
        print(f"check {sel} r=5 against common_all_s{seed}.csv: max abs difference {diff:.3g}", flush=True)
        if diff > 1e-9:
            raise SystemExit("r = 5 rows do not reproduce the primary run")
    df.to_csv(f"{OUT}/common_sweep_s{seed}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    run(int(sys.argv[1]))
