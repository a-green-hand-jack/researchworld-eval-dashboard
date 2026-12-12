"""Split-half certificate on the efficient arms (Brief C4 and C4b): two halves of one run's own coalitions.

shap's runs do not expose their coalitions, so the two efficient arms that carry no run-level standard error are
re-implemented here on the same value game (estimators.BackgroundGame), with the coalitions exposed. Each run is
then split into two halves of the same sample:
- kernel_wls: paired Shapley-kernel sample. A size s is drawn with probability proportional to (d - 1) / (s (d - s)),
  a uniform subset of that size, and its complement; the efficiency-constrained least squares on the sample (uniform
  weights, since the draw already carries the kernel);
- permutation: antithetic permutations, each with its reverse; the marginal contributions along each order.

Budget B is the number of coalitions evaluated (each on the m background rows), so rows = B * m. The empty and the
full coalition are the edge cases and cost nothing for either arm. For permutation the run holds B // (2 (d - 1))
permutation pairs, so its coalition count is at most B.

Split-half rule: the top-k set of the full run is certified when the two halves, each at B / 2, give the same top-k
set. Its calibration is scored on the same run: P(top-k of the run = top-k of the target | certified).

Usage: python halves.py --cell ../results/cell_german_GBDT_s0_logodds.npz --subset ../results/subset_german_GBDT_s0.json
       --out ../results/tables/halves_german_GBDT_s0.csv
Output: one row per instance, arm, budget, rerun and k: the split-half decision (cert), correct (top-k of the full run
= top-k of the target), rel_l2 of the full run, coalitions and rows, and the efficiency gap of the full run.
"""
import argparse
import json
import os
import warnings
import numpy as np
import pandas as pd

from analyze import topk
from common import background_and_instances, fit_model, load_dataset, logit_fn
from estimators import BackgroundGame
from run_cell import derive_seed

warnings.filterwarnings("ignore")

ARMS = ["kernel_wls", "permutation"]
KS = [1, 3, 5]


def kernel_sample(d, n_pairs, rng):
    """2 n_pairs coalitions: each draw with its complement, the draws ordered (pair 0, pair 1, ...)."""
    sizes = np.arange(1, d)
    p = (d - 1) / (sizes * (d - sizes))
    p = p / p.sum()
    Z = np.zeros((n_pairs, d), dtype=bool)
    for i, s in enumerate(rng.choice(sizes, size=n_pairs, p=p)):
        Z[i, rng.permutation(d)[:s]] = True
    return np.stack([Z, ~Z], axis=1).reshape(-1, d)


def fit_efficient(Z, y, total):
    """Least squares of y = Z phi with sum(phi) = total (the last feature eliminated by the constraint)."""
    A = Z[:, :-1].astype(float) - Z[:, -1:].astype(float)
    head = np.linalg.lstsq(A, y - Z[:, -1] * total, rcond=None)[0]
    return np.append(head, total - head.sum())


def permutation_orders(d, n_pairs, rng):
    """(n_pairs, 2, d): each permutation and its reverse."""
    orders = np.array([rng.permutation(d) for _ in range(n_pairs)])
    return np.stack([orders, orders[:, ::-1]], axis=1)


def permutation_pairs(game, orders, v0, v1):
    """Per pair, the efficient estimate: mean over the two orders of the marginal contributions, shape (n_pairs, d)."""
    n, _, d = orders.shape
    rank = np.argsort(orders, axis=-1)
    Z = rank[:, :, None, :] < np.arange(1, d)[None, None, :, None]  # prefixes of length 1 .. d - 1
    v = game.value(Z.reshape(-1, d)).reshape(n, 2, d - 1)
    v = np.concatenate([np.full((n, 2, 1), v0), v, np.full((n, 2, 1), v1)], axis=-1)
    contrib = np.zeros((n, 2, d))
    np.put_along_axis(contrib, orders, np.diff(v, axis=-1), axis=-1)
    return contrib.mean(axis=1)


def run(arm, game, v0, v1, B, rng):
    """One run at budget B: (full, half A, half B) estimates and the coalitions evaluated."""
    d = game.n
    total = v1 - v0
    if arm == "kernel_wls":
        n_pairs = B // 2
        Z = kernel_sample(d, n_pairs, rng)
        y = game.value(Z) - v0
        h = 2 * (n_pairs // 2)  # rows of the first half: whole pairs
        return (fit_efficient(Z, y, total), fit_efficient(Z[:h], y[:h], total),
                fit_efficient(Z[h:], y[h:], total)), len(Z)
    n_pairs = max(B // (2 * (d - 1)), 2)
    pairs = permutation_pairs(game, permutation_orders(d, n_pairs, rng), v0, v1)
    ha = n_pairs // 2
    return (pairs.mean(axis=0), pairs[:ha].mean(axis=0), pairs[ha:].mean(axis=0)), 2 * n_pairs * (d - 1)


def load_refit(cell):
    z = np.load(cell, allow_pickle=True)
    meta = json.loads(str(z["meta"]))
    if meta["output"] != "logodds":
        raise SystemExit("halves.py runs the log-odds output only")
    inst_idx = z["inst_idx"]
    _, _, Xte, _, _, _ = load_dataset(meta["dataset"], meta["d"])
    bg, _, _, feats, _ = background_and_instances(meta["dataset"], meta["d"])
    mod = fit_model(meta["dataset"], meta["model"], meta["seed"], meta["d"], meta.get("depth", 3))
    f = logit_fn(mod, feats)
    inst = Xte.values.astype(float)[inst_idx]
    gap = np.abs(f(inst) - z["fx"]).max()
    if gap > 1e-8:
        raise SystemExit(f"{cell}: refit does not reproduce fx (max gap {gap:.2e})")
    return z, meta, f, bg, inst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", required=True)
    ap.add_argument("--subset", default=None, help="json with 'positions' into the cell's instances")
    ap.add_argument("--arms", nargs="+", default=ARMS)
    ap.add_argument("--budgets", nargs="+", type=int, default=[512, 1024, 2048, 4096])
    ap.add_argument("--reruns", type=int, default=20)
    ap.add_argument("--out", required=True, help="csv, one row per draw and k")
    args = ap.parse_args()

    z, meta, f, bg, inst = load_refit(args.cell)
    pos = json.load(open(args.subset))["positions"] if args.subset else list(range(len(inst)))
    target = z["target"]
    d = inst.shape[1]
    recs = []
    for i in pos:
        game = BackgroundGame(f, inst[i], bg)
        v0, v1 = game.edge_cases()
        tk = {k: topk(target[i], k) for k in KS}
        for arm in args.arms:
            for B in args.budgets:
                for r in range(args.reruns):
                    rng = np.random.default_rng(derive_seed("halves", meta["dataset"], i, arm, B, r))
                    (full, ha, hb), coal = run(arm, game, v0, v1, B, rng)
                    err = np.linalg.norm(full - target[i]) / np.linalg.norm(target[i])
                    for k in KS:
                        recs.append(dict(
                            inst_idx=int(z["inst_idx"][i]), arm=arm, budget=B, rerun=r, k=k,
                            coalitions=coal, rows=coal * bg.shape[0], rel_l2=err,
                            cert=topk(ha, k) == topk(hb, k), correct=topk(full, k) == tk[k],
                            efficiency_gap=abs(full.sum() - (v1 - v0))))
        print(f"inst {i} done", flush=True)
    df = pd.DataFrame(recs)
    df.to_csv(args.out, index=False)
    print("max efficiency gap", df["efficiency_gap"].max())


if __name__ == "__main__":
    main()
