"""Rank sensitivity of aopt and pivoted QR on the HELM Lite block (common targets; experiment-repo#6).

The MTEB claim that the unregularised selectors lose where their rank exceeds k is tested on HELM at ranks 2 and 3, in
addition to the rank 5 of common_targets.py. Same folds, targets, inner folds and pool as common_targets.py (design()
with the same generator), so the 100 random draws of common_helm_all_s<seed>.csv are the reference for every row.
Per seed and fold: the selector orders are taken over the pool at rank r (as order_pool does), the predictors ridge,
knn and lowrank are tuned by inner CV on the same inner orders, as in common_targets.py.

Output per seed: /hutian/work/results/helm_rank_s<seed>.csv, rows as common_targets.py with selector "<sel>_r<r>".
Usage: python3 helm_rank.py <seed>            run one seed
       python3 helm_rank.py summary           paired differences against random, all seeds, with intervals
"""

import glob
import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_helm, order_aopt, order_pivqr, standardise  # noqa: E402
from common_targets import K_GRID_HELM, N_TARGET_HELM, design, per_model_rmse, tune  # noqa: E402
import helm_summary as hs  # noqa: E402

OUT = "/hutian/work/results"
RANKS = (2, 3)
SELECTORS = {"aopt": order_aopt, "pivqr": order_pivqr}
PRED = ["ridge", "knn", "lowrank"]


def run(seed):
    block = load_helm()
    Y = block.values
    models = block.index.values
    families = pd.Series("helm", index=block.columns).values
    N = Y.shape[1]
    rows = []
    t0 = time.time()
    for fold, (tr, te) in enumerate(KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", families, N, np.random.default_rng([seed, fold, 3]), N_TARGET_HELM)
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        tm = models[te]
        for sel, fn in SELECTORS.items():
            for r in RANKS:
                order = pool[fn(Ztr[:, pool], r=r)]
                inner_orders = [pool[fn(Ztr[itr][:, pool], r=r)] for itr, _ in inner]
                for k in K_GRID_HELM:
                    S = order[:k]
                    inner_S = [o[:k] for o in inner_orders]
                    for pname in PRED:
                        hp, _ = tune(pname, Ztr, inner, inner_S, T)
                        err = per_model_rmse(PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T], Zte, T)
                        for i in range(len(tm)):
                            rows.append({"seed": seed, "fold": fold, "model": tm[i], "selector": f"{sel}_r{r}",
                                         "predictor": pname, "k": k, "hp": str(hp), "rmse": err[i],
                                         "chosen": False, "n_pool": len(pool)})
        print(f"seed {seed} fold {fold} done, {time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(f"{OUT}/helm_rank_s{seed}.csv", index=False)
    print("rows", len(rows), "wall", round(time.time() - t0), "s", flush=True)


def summary():
    # r = 5 (aopt, pivqr) and the random draws come from the common-target run; k = 7 is the full pool (not compared)
    files = sorted(glob.glob(f"{OUT}/common_helm_all_s*.csv"))
    base = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    base["selector"] = base.selector.str.replace(r"^random_d\d+$", "random", regex=True)
    base = base[base.selector.isin(["random", "aopt", "pivqr"])]
    rank = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{OUT}/helm_rank_s*.csv"))], ignore_index=True)
    df = pd.concat([base[hs.COLS], rank[hs.COLS]], ignore_index=True)
    diffs = hs.paired_diff(df[df.k < 7], "common")
    diffs.to_csv(f"{OUT}/helm_rank_diff.csv", index=False)
    pd.set_option("display.width", 200)
    print("selector minus random, common targets, HELM (negative = selector better); r = 5 is common_targets.py")
    print(diffs.round(4).to_string(index=False))


if __name__ == "__main__":
    if sys.argv[1] == "summary":
        summary()
    else:
        run(int(sys.argv[1]))
