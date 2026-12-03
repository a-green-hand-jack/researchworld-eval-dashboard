"""S1 (Bayesian greedy, h2_family.py) and its fold-in predictor on the HELM Lite block, common targets.

Same design as common_targets.py on the HELM block (dataset "helm"): per outer fold of the 90 models, the same
three targets T and the same seven-task pool (design() with the same generator), the same inner folds. The
selector is S1 as in h2_family.py: the rank r is chosen once per outer fold by held-out likelihood over the inner
splits (choose_rank, cap 8), the fold-in loadings and noise come from the training models, and the greedy order is
taken over the pool. Predictors: fa (posterior mean, no tuning), ridge and knn tuned by inner CV, with the S1 order
recomputed on each inner-training set. Also the 100 random draws of common_targets.py with the fa predictor (the
same orders), so that S1 with fa has a random reference on the same targets. The rows follow common_targets.py, so
helm_summary.py reads them with the common-target file. Output: /hutian/work/results/helm_s1_s<seed>.csv.

Usage: python3 helm_s1.py <seed>
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_helm, standardise  # noqa: E402
from common_targets import (  # noqa: E402
    K_GRID_HELM,
    N_DRAWS_HELM,
    N_TARGET_HELM,
    design,
    order_pool,
    per_model_rmse,
    tune,
)
from h2_family import choose_rank, fa, fa_predict, order_s1  # noqa: E402

OUT = "/hutian/work/results"
PRED = ["fa", "ridge", "knn", "lowrank"]


def run(seed):
    block = load_helm()
    Y = block.values
    models = block.index.values
    N = Y.shape[1]
    families = pd.Series("helm", index=block.columns).values
    kmax = max(K_GRID_HELM)
    rows = []
    t0 = time.time()
    for fold, (tr, te) in enumerate(KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", families, N, np.random.default_rng([seed, fold, 3]), N_TARGET_HELM)
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        r, scores = choose_rank(Ztr, inner)
        L, psi = fa(Ztr, r)
        order = order_s1(L, psi, pool, K=kmax)
        inner_orders = []
        for itr, _ in inner:
            Zi, _, _, _ = standardise(Ztr[itr], Ztr[itr])
            Li, psii = fa(Zi, r)
            inner_orders.append(order_s1(Li, psii, pool, K=kmax))
        tm = models[te]
        base = dict(seed=seed, fold=fold, mode="all", n_targets=len(T), n_pool=len(pool), rank=r)
        for k in K_GRID_HELM:
            S = order[:k]
            inner_S = [o[:k] for o in inner_orders]
            for pname in PRED:
                if pname == "fa":
                    pred = fa_predict(L, psi, S, Zte[:, S])[:, T]
                    hp = "{}"
                else:
                    hp_best, _ = tune(pname, Ztr, inner, inner_S, T)
                    fn = PREDICTORS[pname][0]
                    pred = fn(Ztr, S, Zte[:, S], **hp_best)[:, T]
                    hp = str(hp_best)
                err = per_model_rmse(pred, Zte, T)
                for i in range(len(tm)):
                    rows.append({**base, "model": tm[i], "selector": "S1", "predictor": pname, "k": k,
                                 "hp": hp, "rmse": err[i], "chosen": False})
        # random draws with the fold-in predictor, the same orders as common_targets.py (same generator), so that
        # S1 with fa has a random reference on the same targets
        for d in range(N_DRAWS_HELM):
            rd = np.random.default_rng([seed, fold, 5, d])
            order_d = order_pool("random", Ztr, pool, rd)
            for k in K_GRID_HELM:
                S = order_d[:k]
                pred = fa_predict(L, psi, S, Zte[:, S])[:, T]
                err = per_model_rmse(pred, Zte, T)
                for i in range(len(tm)):
                    rows.append({**base, "model": tm[i], "selector": f"random_d{d}", "predictor": "fa", "k": k,
                                 "hp": "{}", "rmse": err[i], "chosen": False})
        print(f"seed {seed} fold {fold} rank {r} done, {time.time() - t0:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/helm_s1_s{seed}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)
    return df


if __name__ == "__main__":
    run(int(sys.argv[1]))
