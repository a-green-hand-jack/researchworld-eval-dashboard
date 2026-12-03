"""Cost-aware selection on the all-task target (question 3 of paper-repo's request): error against total evaluation cost.

Same folds, targets and tuning as common_targets.py (mode "all"), with each revealed set's cost = sum of the
per-task median evaluation time (seconds, build_cost_matrix.py). Selectors:
- aopt_cost: greedy A-optimal design per unit cost: add the task with the largest drop in
  trace((V_S'V_S + I)^-1 V'V) per second; V = top-5 right singular vectors of the training matrix (ridge prior I);
- facility_cost: greedy facility location per unit cost: largest gain in the covered |correlation| per second;
- cheap: the cheapest tasks first (cost-only reference, ignores the structure);
- random: N_DRAWS draws (cost-blind reference, as in common_targets.py).
Cost-blind selectors (facility, pivqr, aopt, kmedoids) are in common_targets.py and are compared at matched cost in
common_targets_summary.py (curves against cumulative cost).

Output: /hutian/work/results/cost_s<seed>.csv, one row per (fold, model, selector, predictor, k): rmse over the targets,
and the cumulative cost of the revealed set.
Usage: python3 cost_aware.py <seed>
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, load_block, standardise  # noqa: E402
from common_targets import K_GRID, N_DRAWS, PRED, design, per_model_rmse, tune  # noqa: E402

OUT = "/hutian/work/results"
DATA = "/hutian/work/data"
SEL = ["aopt_cost", "facility_cost", "cheap"]


def order_aopt_cost(Z, pool, c, r=5):
    """Greedy A-optimal design with the ridge prior I, scored as the drop in mean leverage per second."""
    _, _, Vt = np.linalg.svd(Z[:, pool], full_matrices=False)
    V = Vt[:r].T
    G = V.T @ V
    n = len(pool)
    cp = c[pool]
    chosen = []
    for _ in range(n):
        cur = np.trace(np.linalg.solve(V[chosen].T @ V[chosen] + np.eye(r), G)) if chosen else np.trace(G)
        best, best_score = None, -np.inf
        for j in range(n):
            if j in chosen:
                continue
            Vs = V[chosen + [j]]
            val = np.trace(np.linalg.solve(Vs.T @ Vs + np.eye(r), G))
            score = (cur - val) / cp[j]
            if score > best_score:
                best, best_score = j, score
        chosen.append(best)
    return pool[np.array(chosen)]


def order_facility_cost(Z, pool, c):
    """Greedy facility location on |correlation| per second."""
    R = np.abs(np.corrcoef(Z[:, pool], rowvar=False))
    n = R.shape[0]
    cp = c[pool]
    cover = np.zeros(n)
    chosen = []
    for _ in range(n):
        gain = (np.maximum(cover[:, None], R).sum(axis=0) - cover.sum()) / cp
        gain[chosen] = -np.inf
        j = int(np.argmax(gain))
        chosen.append(j)
        cover = np.maximum(cover, R[:, j])
    return pool[np.array(chosen)]


def run(seed):
    block, families = load_block(min_models=100)
    Y = block.values
    models = block.index.values
    N = Y.shape[1]
    cost_df = pd.read_csv(f"{DATA}/cost_per_task.csv").set_index("task")["median_seconds"]
    c_all = cost_df.reindex(block.columns).fillna(cost_df.median()).values
    rows = []
    t0 = time.time()
    for fold, (tr, te) in enumerate(KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", families.reindex(block.columns).values, N,
                            np.random.default_rng([seed, fold, 3]))
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        tm = models[te]
        base = dict(seed=seed, fold=fold, n_targets=len(T), n_pool=len(pool))

        def add(pred_rmse, selector, predictor, k, cum_cost):
            for i in range(len(tm)):
                rows.append({**base, "model": tm[i], "selector": selector, "predictor": predictor, "k": k,
                             "cost": cum_cost, "rmse": pred_rmse[i]})

        def score_order(name, order_pool_full, inner_orders):
            for k in K_GRID:
                S = order_pool_full[:k]
                inner_S = [o[:k] for o in inner_orders]
                cum = float(c_all[S].sum())
                for pname in PRED:
                    hp, _ = tune(pname, Ztr, inner, inner_S, T)
                    pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                    add(per_model_rmse(pred, Zte, T), name, pname, k, cum)

        for sel in SEL:
            if sel == "cheap":
                order = pool[np.argsort(c_all[pool], kind="stable")]
                inner_orders = [order for _ in inner]
            else:
                fn = order_aopt_cost if sel == "aopt_cost" else order_facility_cost
                order = fn(Ztr, pool, c_all)
                inner_orders = [fn(Ztr[itr], pool, c_all) for itr, _ in inner]
            score_order(sel, order, inner_orders)
            print(f"seed {seed} fold {fold} {sel} done, {time.time() - t0:.0f}s", flush=True)
        for d in range(N_DRAWS):
            rd = np.random.default_rng([seed, fold, 5, d])
            order_d = pool[rd.permutation(len(pool))]
            inner_d = [pool[rd.permutation(len(pool))] for _ in inner]
            score_order("random", order_d, inner_d)
        print(f"seed {seed} fold {fold} random done, {time.time() - t0:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/cost_s{seed}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
