"""Error(k) on one common target set per fold, for every selector (question 1 of paper-repo's request).

Per seed and outer fold (5 folds over models, as in run_protocol.py):
- standardise tasks on the training models;
- the targets T are fixed for the fold, and every selector picks its k revealed tasks from the candidate pool
  only, so all selectors are scored on the same targets. Mode "all": T is a random block of N_TARGET tasks
  drawn once per fold, the pool is the other tasks. Mode "family:<name>": T is one task family, the pool is the
  tasks of the other families (group transfer);
- ridge, kNN and low-rank fold-in, each tuned by inner CV over training models on T (same inner folds as the
  protocol, selections recomputed on each inner-training set);
- random: N_DRAWS draws per fold, each with its own tuned hyperparameters (random_d<j> in the protocol);
- floor: each target predicted from every task the mode allows as revealed (mode all: all other N-1 tasks;
  family mode: all tasks outside the family), by each predictor tuned by inner CV. Row "chosen" marks, per fold,
  the predictor with the lowest inner-CV error;
- global mean: the training mean of each target (zero after standardisation).

Output: /hutian/work/results/common_<tag>_s<seed>.csv, one row per (fold, model, selector, predictor, k):
the RMSE over T for that held-out model. Intervals and the gap-fraction k are in common_targets_summary.py.
Optional split "time:<frac>": one outer fold, the most recent <frac> of models (release date, as run_protocol.py
"time") held out; the other folds and the global mean are as above, and the output is tagged _time<percent>.
Usage: python3 common_targets.py <mode> <seed> [time:<frac>] [dataset], mode "all" or "family:<name>",
dataset "mteb" (default) or "helm": the HELM Lite block (10 scenarios), three targets per fold, seven in the pool,
100 random draws per fold; output tagged helm_<mode>.
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import (  # noqa: E402
    PREDICTORS,
    SELECTORS,
    hp_grid,
    load_block,
    load_helm,
    rmse,
    select_kmedoids,
    standardise,
)
from run_protocol import temporal_split  # noqa: E402

K_GRID = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 40, 60, 80]
K_GRID_HELM = [1, 2, 3, 4, 5, 6, 7]  # HELM block: ten scenarios, pool of seven after three targets
SEL = ["facility", "kmedoids", "pivqr", "aopt"]
PRED = ["ridge", "knn", "lowrank"]
N_TARGET = 40
N_TARGET_HELM = 3
N_DRAWS = 20
N_DRAWS_HELM = 100
OUT = "/hutian/work/results"


def design(mode, families, N, rng, n_target=N_TARGET):
    """Targets T, candidate pool and the tasks the floor may reveal, for one fold."""
    if mode == "all":
        T = np.sort(rng.choice(N, n_target, replace=False))
        pool = np.setdiff1d(np.arange(N), T)
        allowed = np.arange(N)
    else:
        fam = mode.split(":", 1)[1]
        T = np.where(families == fam)[0]
        pool = np.where(families != fam)[0]
        allowed = pool
    return T, pool, allowed


def order_pool(sel, Z, pool, rng):
    """Ordering of the candidate pool (global task indices) by a selector on training matrix Z."""
    if sel == "random":
        return pool[rng.permutation(len(pool))]
    return pool[SELECTORS[sel](Z[:, pool], rng=rng)]


def pick(sel, Z, pool, k, rng):
    """Revealed set of size k from the pool; kmedoids is not nested, so it is recomputed for each k."""
    if sel == "kmedoids":
        return pool[select_kmedoids(Z[:, pool], k, rng)]
    raise ValueError(sel)


def tune(pname, Ztr, inner, inner_S, T):
    """Hyperparameters of a predictor by inner CV over training models, scored on the targets T."""
    fn, grid = PREDICTORS[pname]
    best, best_err = None, np.inf
    for hp in hp_grid(grid):
        errs = []
        for (itr, ite), S in zip(inner, inner_S):
            Zo = Ztr[ite]
            pred = fn(Ztr[itr], S, Zo[:, S], **hp)[:, T]
            errs.append(rmse(pred, Zo[:, T]))
        err = float(np.mean(errs))
        if err < best_err:
            best, best_err = hp, err
    return best, best_err


def floor_pred(pname, hp, Ztr, Zeval, T, allowed):
    """Each target predicted from every allowed task except itself, by predictor pname."""
    fn = PREDICTORS[pname][0]
    out = np.zeros((Zeval.shape[0], len(T)))
    for jj, j in enumerate(T):
        S = allowed[allowed != j]
        out[:, jj] = fn(Ztr, S, Zeval[:, S], **hp)[:, j]
    return out


def per_model_rmse(pred, Zte, T):
    return np.sqrt(np.mean((pred - Zte[:, T]) ** 2, axis=1))


def run(mode, seed, split="kfold", dataset="mteb"):
    if dataset == "helm":
        block = load_helm()
        families = pd.Series("helm", index=block.columns)
        k_grid, n_target, n_draws = K_GRID_HELM, N_TARGET_HELM, N_DRAWS_HELM
    else:
        block, families = load_block(min_models=100)
        k_grid, n_target, n_draws = K_GRID, N_TARGET, N_DRAWS
    Y = block.values
    models = block.index.values
    fam = families.reindex(block.columns).values
    N = Y.shape[1]
    rows = []
    t0 = time.time()
    if split.startswith("time:"):
        outer = temporal_split(models, float(split.split(":", 1)[1]))
    else:
        outer = KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)
    for fold, (tr, te) in enumerate(outer):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, allowed = design(mode, fam, N, np.random.default_rng([seed, fold, 3]), n_target)
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        tm = models[te]
        base = dict(seed=seed, fold=fold, mode=mode, n_targets=len(T), n_pool=len(pool))

        def add(pred_rmse, selector, predictor, k, hp, chosen=False):
            for i in range(len(tm)):
                rows.append({**base, "model": tm[i], "selector": selector, "predictor": predictor, "k": k,
                             "hp": hp, "rmse": pred_rmse[i], "chosen": chosen})

        # global mean: the training mean of every target
        add(per_model_rmse(np.zeros((len(te), len(T))), Zte, T), "none", "mean", 0, "{}")

        # floor: every target from all allowed tasks, predictor chosen by inner CV
        floor = {}
        for pname in PRED:
            hp, inner_err = tune_floor(pname, Ztr, inner, T, allowed)
            pred = floor_pred(pname, hp, Ztr, Zte, T, allowed)
            floor[pname] = (hp, inner_err, pred)
        best = min(PRED, key=lambda p: floor[p][1])
        for pname in PRED:
            hp, inner_err, pred = floor[pname]
            add(per_model_rmse(pred, Zte, T), "floor", pname, len(allowed), str(hp), chosen=pname == best)
        print(f"{mode} seed {seed} fold {fold} floor done, {time.time() - t0:.0f}s", flush=True)

        # selectors on the candidate pool, nested orders for the greedy rules
        rng = np.random.default_rng([seed, fold, 4])
        inner_orders = {}
        orders = {}
        for sel in SEL:
            if sel == "kmedoids":
                continue
            orders[sel] = order_pool(sel, Ztr, pool, rng)
            inner_orders[sel] = [order_pool(sel, Ztr[itr], pool, rng) for itr, _ in inner]
        for sel in SEL:
            for k in k_grid:
                if sel == "kmedoids":
                    S = pick(sel, Ztr, pool, k, rng)
                    inner_S = [pick(sel, Ztr[itr], pool, k, rng) for itr, _ in inner]
                else:
                    S = orders[sel][:k]
                    inner_S = [o[:k] for o in inner_orders[sel]]
                for pname in PRED:
                    hp, _ = tune(pname, Ztr, inner, inner_S, T)
                    pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                    add(per_model_rmse(pred, Zte, T), sel, pname, k, str(hp))
            print(f"{mode} seed {seed} fold {fold} sel {sel} done, {time.time() - t0:.0f}s", flush=True)

        # random reference: N_DRAWS draws, each with its own inner-CV hyperparameters
        for d in range(n_draws):
            rd = np.random.default_rng([seed, fold, 5, d])
            order_d = order_pool("random", Ztr, pool, rd)
            inner_d = [order_pool("random", Ztr[itr], pool, rd) for itr, _ in inner]
            for k in k_grid:
                S = order_d[:k]
                inner_S = [o[:k] for o in inner_d]
                for pname in PRED:
                    hp, _ = tune(pname, Ztr, inner, inner_S, T)
                    pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                    add(per_model_rmse(pred, Zte, T), f"random_d{d}", pname, k, str(hp))
        print(f"{mode} seed {seed} fold {fold} random done, {time.time() - t0:.0f}s", flush=True)

    df = pd.DataFrame(rows)
    tag = mode.replace(":", "_")
    if dataset == "helm":
        tag = "helm_" + tag
    if split != "kfold":
        tag += "_time" + str(round(100 * float(split.split(":", 1)[1])))
    df.to_csv(f"{OUT}/common_{tag}_s{seed}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)
    return df


def tune_floor(pname, Ztr, inner, T, allowed):
    """Floor hyperparameters by inner CV over training models, on the targets T."""
    grid = PREDICTORS[pname][1]
    best, best_err = None, np.inf
    for hp in hp_grid(grid):
        errs = []
        for itr, ite in inner:
            pred = floor_pred(pname, hp, Ztr[itr], Ztr[ite], T, allowed)
            errs.append(rmse(pred, Ztr[ite][:, T]))
        err = float(np.mean(errs))
        if err < best_err:
            best, best_err = hp, err
    return best, best_err


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    split = sys.argv[3] if len(sys.argv) > 3 else "kfold"
    dataset = sys.argv[4] if len(sys.argv) > 4 else "mteb"  # mteb | helm
    run(mode, seed, split, dataset)
