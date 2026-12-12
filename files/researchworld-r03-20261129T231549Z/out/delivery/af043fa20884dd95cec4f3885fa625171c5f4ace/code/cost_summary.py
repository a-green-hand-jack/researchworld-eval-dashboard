"""Error against total evaluation cost: cost-aware and cost-blind selectors on the all-task target (question 3 of
paper-repo's request).

Cost of a revealed set = sum of the per-task median evaluation_time (cost_per_task.csv). Cost-aware rows (aopt_cost,
facility_cost, cheap, random) come from cost_aware.py (cost_s<seed>.csv). Cost-blind rows (facility, kmedoids, pivqr,
aopt) come from common_targets.py (common_all_s<seed>.csv), whose revealed sets are not written to disk: their cost is
recomputed by replaying the same selector calls in the same random order (blind_costs). The replay is checked: for
seed 0, fold 0, the RMSE of each replayed set under the predictor and hyperparameters common_targets.py stored must
equal the stored RMSE (replay_check), so the cost and the RMSE of each row refer to the same set.

Matched cost: for each selector, predictor and fold, the largest k whose cumulative cost is at most a budget b; the
RMSE of the fold's held-out models at that k. Budgets: N_BUDGETS geometric points between the smallest fold-level cost
at k = 2 and the largest at k = 30 (fixed before the run). Rows are written only where every fold reaches a k at b.
Intervals: percentile bootstrap over held-out models (2000 draws, seed 12345).

Writes /hutian/work/results/cost_curve.csv (one row per selector, predictor, k: mean cost, RMSE, CI) and
/hutian/work/results/cost_matched.csv (one row per selector, predictor, budget: k reached, RMSE, CI).
Usage: python3 cost_summary.py
"""

import ast
import glob
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_block, standardise  # noqa: E402
from common_targets import K_GRID, design, order_pool, per_model_rmse, pick  # noqa: E402

RES = "/hutian/work/results"
DATA = "/hutian/work/data"
B = 2000
N_BUDGETS = 8
BLIND = ["facility", "kmedoids", "pivqr", "aopt"]


def task_cost(columns):
    cost = pd.read_csv(f"{DATA}/cost_per_task.csv").set_index("task")["median_seconds"]
    return cost.reindex(columns).fillna(cost.median()).values


def blind_costs(seed, Y, fam, N, c):
    """Cumulative cost and revealed set of each cost-blind selector for every k, replaying common_targets.run's calls."""
    rows, sets = [], {}
    for fold, (tr, te) in enumerate(KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)):
        Ztr, _, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", fam, N, np.random.default_rng([seed, fold, 3]))
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        rng = np.random.default_rng([seed, fold, 4])
        orders = {}
        for sel in ["facility", "pivqr", "aopt"]:
            orders[sel] = order_pool(sel, Ztr, pool, rng)
            for itr, _ in inner:
                order_pool(sel, Ztr[itr], pool, rng)
        for sel in ["facility", "pivqr", "aopt"]:
            for k in K_GRID:
                sets[(seed, fold, sel, k)] = orders[sel][:k]
                rows.append((seed, fold, sel, k, float(c[orders[sel][:k]].sum())))
        for k in K_GRID:
            S = pick("kmedoids", Ztr, pool, k, rng)
            for itr, _ in inner:
                pick("kmedoids", Ztr[itr], pool, k, rng)
            sets[(seed, fold, "kmedoids", k)] = S
            rows.append((seed, fold, "kmedoids", k, float(c[S].sum())))
    return pd.DataFrame(rows, columns=["seed", "fold", "selector", "k", "cost"]), sets


def replay_check(seed, Y, fam, N, common, sets):
    """Stored RMSE of common_targets.py against the RMSE of the replayed set, for fold 0 (largest difference printed)."""
    tr, te = next(KFold(n_splits=5, shuffle=True, random_state=seed).split(Y))
    Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
    T, _, _ = design("all", fam, N, np.random.default_rng([seed, 0, 3]))
    worst = 0.0
    for sel in BLIND:
        for k in (5, 20):
            g = common[(common.seed == seed) & (common.fold == 0) & (common.selector == sel) & (common.k == k)
                       & (common.predictor == "lowrank")]
            hp = ast.literal_eval(g.hp.iloc[0])
            pred = PREDICTORS["lowrank"][0](Ztr, sets[(seed, 0, sel, k)], Zte[:, sets[(seed, 0, sel, k)]], **hp)[:, T]
            re = per_model_rmse(pred, Zte, T)
            worst = max(worst, float(np.abs(re - g.rmse.values).max()))
    print(f"replay check, seed {seed} fold 0, lowrank k in (5, 20): max |replayed - stored| = {worst:.2e}")
    if worst > 1e-6:
        raise SystemExit("replay does not reproduce the stored RMSE")


def boot_mean(x, idx):
    boots = x[idx].mean(axis=1)
    return float(x.mean()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def main():
    block, families = load_block(min_models=100)
    Y = block.values
    N = Y.shape[1]
    fam = families.reindex(block.columns).values
    c = task_cost(block.columns)

    aware = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RES}/cost_s*.csv"))], ignore_index=True)
    seeds = sorted(aware.seed.unique())
    common = pd.concat([pd.read_csv(f"{RES}/common_all_s{s}.csv") for s in seeds], ignore_index=True)
    common = common[common.selector.isin(BLIND)]
    blind, sets = [], {}
    for s in seeds:
        df, got = blind_costs(s, Y, fam, N, c)
        blind.append(df)
        sets.update(got)
    blind = pd.concat(blind, ignore_index=True)
    replay_check(seeds[0], Y, fam, N, common, sets)
    common = common.merge(blind, on=["seed", "fold", "selector", "k"], how="left", validate="many_to_one")
    if common.cost.isna().any():
        raise SystemExit("replayed cost missing for some blind rows")
    rows = pd.concat([common[["seed", "fold", "model", "selector", "predictor", "k", "cost", "rmse"]],
                      aware[["seed", "fold", "model", "selector", "predictor", "k", "cost", "rmse"]]],
                     ignore_index=True)
    per = rows.groupby(["selector", "predictor", "k", "seed", "fold", "model"], as_index=False).agg(
        rmse=("rmse", "mean"), cost=("cost", "mean"))
    models = np.array(sorted(per.model.unique()))
    idx = np.random.default_rng(12345).integers(0, len(models), size=(B, len(models)))

    curve = []
    for (sel, pred, k), g in per.groupby(["selector", "predictor", "k"]):
        m = g.groupby("model").rmse.mean().reindex(models).values
        mean, lo, hi = boot_mean(m, idx)
        curve.append((sel, pred, int(k), len(models), g.cost.mean(), mean, lo, hi))
    curve = pd.DataFrame(curve, columns=["selector", "predictor", "k", "n_models", "mean_cost", "rmse", "ci_lo", "ci_hi"])
    curve.to_csv(f"{RES}/cost_curve.csv", index=False)

    # matched cost: for each seed and fold, the largest k whose cumulative cost is within the budget
    unit = per.groupby(["selector", "predictor", "seed", "fold", "k"]).cost.mean().reset_index()
    budgets = np.geomspace(unit[unit.k == 2].cost.min(), unit[unit.k == 30].cost.max(), N_BUDGETS)
    units = unit[["seed", "fold"]].drop_duplicates()
    matched = []
    for (sel, pred), g in unit.groupby(["selector", "predictor"]):
        for b in budgets:
            within = g[g.cost <= b].groupby(["seed", "fold"]).k.max()
            if len(within) < len(units):
                continue
            rows_b = [per[(per.selector == sel) & (per.predictor == pred) & (per.seed == s) & (per.fold == f)
                          & (per.k == k)] for (s, f), k in within.items()]
            x = pd.concat(rows_b).groupby("model").rmse.mean().reindex(models).values
            mean, lo, hi = boot_mean(x, idx)
            matched.append((sel, pred, round(float(b), 1), float(within.median()), len(models), mean, lo, hi))
    matched = pd.DataFrame(matched, columns=["selector", "predictor", "budget_s", "k_median", "n_models", "rmse",
                                             "ci_lo", "ci_hi"])
    matched.to_csv(f"{RES}/cost_matched.csv", index=False)
    print(f"seeds {seeds}, folds per seed 5, models {len(models)}")
    print(curve[curve.predictor == "lowrank"].round(3).to_string(index=False))
    print(matched[matched.predictor == "lowrank"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
