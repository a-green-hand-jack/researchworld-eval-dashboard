"""Protocol: select k tasks from training models, reveal them for held-out models, predict the rest.

For each repetition (seed) and outer fold over models:
- standardise per task on the training fold;
- choose the k revealed tasks by each selection rule, using training models only;
- for each predictor, tune its hyperparameters by an inner CV over training models
  (inner selection repeats the same rule on inner-training data, so tuning sees no held-out model);
- predict every task for each held-out model from its k revealed scores; score the unrevealed tasks.

Random draws: with n_random > 1, each fold also scores n_random - 1 further random selections, labelled
random_d<j>. They use their own generator, so every other row is the same as with n_random = 1.

Output: one CSV row per (seed, fold, selector, k, predictor, held-out model).
"""

import json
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
    load_olb,
    rank_normalise,
    rmse,
    select_kmedoids,
    spearman,
    standardise,
)

K_GRID = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 40, 60, 80]
K_GRID_OLB = [1, 2, 3, 4, 5]  # the Open LLM block has six benchmarks, so k < 6
K_GRID_HELM = [1, 2, 3, 4, 5, 6, 7]  # the HELM block has ten scenarios; k <= 7 leaves at least three unrevealed
SELECTOR_NAMES = ["random", "facility", "pivqr", "aopt", "kmedoids"]
OUT = "/hutian/work/results"
DATES = "/hutian/work/data/mteb_model_dates.csv"


def tune(pred_name, Ztr, inner, inner_orders, selector, k):
    """Pick the predictor's hyperparameters by inner CV over training models.

    The inner selection reuses orderings computed once per outer fold on each inner-training set;
    kmedoids is recomputed for each k because it is not nested.
    """
    fn, grid = PREDICTORS[pred_name]
    best_hp, best_err = None, np.inf
    for hp in hp_grid(grid):
        errs = []
        for i, (tr_idx, te_idx) in enumerate(inner):
            Zi, Zo = Ztr[tr_idx], Ztr[te_idx]
            if selector == "kmedoids":
                S = select_kmedoids(Zi, k, np.random.default_rng(i))
            else:
                S = inner_orders[selector][i][:k]
            pred = fn(Zi, S, Zo[:, S], **hp)
            mask = np.ones(Zo.shape[1], bool)
            mask[S] = False
            errs.append(rmse(pred[:, mask], Zo[:, mask]))
        err = float(np.mean(errs))
        if err < best_err:
            best_hp, best_err = hp, err
    return best_hp


def temporal_split(models, frac=0.2):
    """Forward split: the most recent `frac` of models (release_date, model_dates.py) are held out."""
    dates = pd.read_csv(DATES).set_index("model")["release_date"]
    t = pd.to_datetime(dates.loc[models], utc=True).astype("int64").values
    cut = np.quantile(t, 1 - frac)
    return [(np.where(t < cut)[0], np.where(t >= cut)[0])]


def group_folds(groups, seed, n_splits=5):
    """Shuffled folds that keep every group (e.g. one base model family) on one side of the split."""
    rng = np.random.default_rng(seed)
    uniq = np.unique(groups)
    fold_of = {g: i % n_splits for i, g in enumerate(rng.permutation(uniq))}
    f = np.array([fold_of[g] for g in groups])
    return [(np.where(f != i)[0], np.where(f == i)[0]) for i in range(n_splits)]


def score(Ztr, Zte, inner, inner_orders, sel, k, S, seed, fold, models_te, label, store=None):
    """Rows for one revealed set S: every predictor, tuned on training models, scored on the held-out models.

    If store is given, the squared error of every unrevealed task is kept too (NaN at revealed tasks),
    so that selectors can be compared on the same target tasks (analyze.py, common_targets).
    """
    N = Zte.shape[1]
    mask = np.ones(N, bool)
    mask[S] = False
    rows = []
    for pname in PREDICTORS:
        hp = tune(pname, Ztr, inner, inner_orders, sel, k)
        fn, _ = PREDICTORS[pname]
        pred = fn(Ztr, S, Zte[:, S], **hp)
        for i in range(Zte.shape[0]):
            rows.append((seed, fold, label, k, pname, json.dumps(hp, sort_keys=True),
                         models_te[i], rmse(pred[i, mask], Zte[i, mask]),
                         spearman(pred[i, mask], Zte[i, mask]), int(mask.sum())))
        if store is not None:
            e2 = (pred - Zte) ** 2
            e2[:, ~mask] = np.nan
            store[f"{label}_k{k}_{pname}"] = e2.astype(np.float32)
    if store is not None:
        store[f"{label}_k{k}_S"] = np.asarray(S, dtype=np.int64)
    return rows


def run(seeds, dataset="mteb", group="none", tag="primary", n_random=1, norm="z", split="kfold"):
    if dataset == "mteb":
        B, families = load_block(min_models=100)
        Y = B.values
        models = B.index.values
        groups = None
        k_grid = K_GRID
    elif dataset == "helm":
        B = load_helm()
        Y = B.values
        models = B.index.values
        groups = None
        k_grid = K_GRID_HELM
    else:
        scores, meta = load_olb()
        Y = scores.values
        models = scores.index.values
        groups = None if group == "none" else meta.loc[models, group].values
        k_grid = K_GRID_OLB
    N = Y.shape[1]
    rows = []
    t0 = time.time()
    for seed in seeds:
        rng = np.random.default_rng(seed)
        if split == "time":
            outer = temporal_split(models)
        elif groups is None:
            outer = KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)
        else:
            outer = group_folds(groups, seed)
        pertask = {}  # per-task squared errors of this seed, keys prefixed by fold
        for fold, (tr, te) in enumerate(outer):
            store = {}
            Ztr, Zte, mu, sd = (rank_normalise if norm == "rank" else standardise)(Y[tr], Y[te])
            # inner folds over training models, for tuning; orderings computed once per fold
            if groups is None:
                inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
            else:
                inner = group_folds(groups[tr], seed + 100)
            order = {}
            inner_orders = {}
            for sel in SELECTOR_NAMES:
                if sel == "kmedoids":
                    continue
                order[sel] = SELECTORS[sel](Ztr, rng=rng)
                inner_orders[sel] = [SELECTORS[sel](Ztr[itr], rng=rng) for itr, _ in inner]
            # baseline: predict the training mean for everything (no revealed tasks)
            zero = np.zeros_like(Zte)
            for i in range(len(te)):
                rows.append((seed, fold, "none", 0, "global_mean", "{}", models[te[i]],
                             rmse(zero[i], Zte[i]), spearman(zero[i], Zte[i]), N))
            store["none_k0_global_mean"] = (Zte ** 2).astype(np.float32)
            store["none_k0_S"] = np.zeros(0, dtype=np.int64)
            for sel in SELECTOR_NAMES:
                for k in k_grid:
                    if sel == "kmedoids":
                        S = select_kmedoids(Ztr, k, rng)
                    else:
                        S = order[sel][:k]
                    rows += score(Ztr, Zte, inner, inner_orders, sel, k, S, seed, fold, models[te], sel,
                                  store=store)
                    print(f"seed {seed} fold {fold} sel {sel} k {k} done, {time.time() - t0:.0f}s", flush=True)
            # further random draws, with their own generator
            rng_extra = np.random.default_rng([seed, fold, 1])
            for d in range(1, n_random):
                order_d = SELECTORS["random"](Ztr, rng=rng_extra)
                inner_d = {"random": [SELECTORS["random"](Ztr[itr], rng=rng_extra) for itr, _ in inner]}
                for k in k_grid:
                    rows += score(Ztr, Zte, inner, inner_d, "random", k, order_d[:k], seed, fold,
                                  models[te], f"random_d{d}", store=store)
                print(f"seed {seed} fold {fold} random draw {d} done, {time.time() - t0:.0f}s", flush=True)
            store["models"] = np.asarray(models[te]).astype(str)
            pertask.update({f"f{fold}_{key}": val for key, val in store.items()})
        np.savez_compressed(f"{OUT}/pertask_{tag}_s{seed}.npz", **pertask)
    df = pd.DataFrame(rows, columns=["seed", "fold", "selector", "k", "predictor", "hp",
                                     "model", "rmse_z", "spearman", "n_eval"])
    df.to_csv(f"{OUT}/protocol_{tag}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s")
    return df


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    seeds = [int(s) for s in sys.argv[1].split(",")] if len(sys.argv) > 1 else [0]
    tag = sys.argv[2] if len(sys.argv) > 2 else "smoke"
    dataset = sys.argv[3] if len(sys.argv) > 3 else "mteb"
    group = sys.argv[4] if len(sys.argv) > 4 else "none"
    n_random = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    norm = sys.argv[6] if len(sys.argv) > 6 else "z"  # z | rank
    split = sys.argv[7] if len(sys.argv) > 7 else "kfold"  # kfold | time (mteb only)
    run(seeds, dataset=dataset, group=group, tag=tag, n_random=n_random, norm=norm, split=split)
