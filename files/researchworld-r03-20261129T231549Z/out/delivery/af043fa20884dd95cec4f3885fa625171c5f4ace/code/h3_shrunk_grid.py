"""Robustness of the H3 shrunk-factor rival to its lam grid (exploratory; the declared class is in h3_inference.py).

The declared shrunk class tunes ridge-shrunk lam in {1, 10, 100} and r in {1, 2, 3}. Its inner CV picks lam = 1 (the
smallest value of the grid) in every fold, so the declared rival sits on the edge of its own grid. This script reruns
the shrunk class on the same folds, S1 selection and targets with lam extended down to 1e-3 and 1e-1, and compares it
with fa (ours) and with the declared shrunk class. Nothing else is rerun.

Writes /hutian/work/results/h3_shrunk_grid_s<seed>.csv (one row per fold, model, k; same columns as h3_s<seed>.csv for
the shrunk predictor, with the extended grid). Usage: python3 h3_shrunk_grid.py <seed>; python3 h3_shrunk_grid.py summary
"""

import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
import h3_inference as h3i  # noqa: E402
from common import load_block, predict_lowrank, standardise  # noqa: E402
from common_targets import design  # noqa: E402
from h2_family import K_H2, choose_rank, fa, fa_predict, fa_rows, order_s1  # noqa: E402
from h3_summary import ALPHA, boot_ci  # noqa: E402

OUT = "/hutian/work/results"
SEEDS = [10, 11, 12, 13, 14]
LAM_EXT = [1e-3, 1e-1, 1.0, 10.0, 100.0]
h3i.GRID["shrunk"] = (predict_lowrank, {"r": [1, 2, 3], "lam": LAM_EXT})


def run(seed):
    block, families = load_block(min_models=100)
    Y = block.values
    models = block.index.values
    fam = families.reindex(block.columns).values
    N = Y.shape[1]
    rows = []
    outer = KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)
    for fold, (tr, te) in enumerate(outer):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", fam, N, np.random.default_rng([seed, fold, 3]))
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        tm = models[te]
        r, _ = choose_rank(Ztr, inner)
        L, psi = fa(Ztr, r)
        order = order_s1(L, psi, pool)
        inner_orders = [order_s1(Li, psii, pool) for Li, psii in (fa_rows(Ztr[itr], r) for itr, _ in inner)]
        for k in K_H2:
            S = order[:k]
            inner_S = [o[:k] for o in inner_orders]
            full, hp, e = h3i.tuned_pred("shrunk", Ztr, S, Zte[:, S], inner, inner_S, T)
            rm, sp, pa = h3i.row_metrics(full, Zte, Ztr, T)
            fa_full = fa_predict(L, psi, S, Zte[:, S])
            rf, sf, pf = h3i.row_metrics(fa_full, Zte, Ztr, T)
            for i in range(len(tm)):
                rows.append(dict(seed=seed, fold=fold, model=tm[i], k=k, r=r, hp=str(hp), inner_rmse=e,
                                 shrunk_rmse=rm[i], shrunk_spearman=sp[i], shrunk_pair_acc=pa[i],
                                 fa_rmse=rf[i], fa_spearman=sf[i], fa_pair_acc=pf[i]))
        print(f"seed {seed} fold {fold} done", flush=True)
    pd.DataFrame(rows).to_csv(f"{OUT}/h3_shrunk_grid_s{seed}.csv", index=False)


def summary():
    df = pd.concat([pd.read_csv(f"{OUT}/h3_shrunk_grid_s{s}.csv") for s in SEEDS], ignore_index=True)
    print("chosen (r, lam) on the extended grid, share of folds:")
    print(df.groupby("hp").size().div(len(df)).round(3).to_string())
    lines = []
    for metric, delta in [("rmse", 0.03), ("spearman", 0.03), ("pair_acc", 0.02)]:
        for k, g in df.groupby("k"):
            if metric == "rmse":
                d = g.fa_rmse - g.shrunk_rmse
            elif metric == "spearman":
                d = (1 - g.fa_spearman) - (1 - g.shrunk_spearman)
            else:
                d = (1 - g.fa_pair_acc) - (1 - g.shrunk_pair_acc)
            pm = d.groupby([g.seed, g.model]).mean().groupby(level=1).mean()
            est, lo, hi = boot_ci(pm, ALPHA)
            lines.append(dict(metric=metric, margin=delta, k=k, d_fa_minus_shrunk_ext=est, ci_lo_95=lo,
                              ci_hi_95=hi, n_models=len(pm)))
    out = pd.DataFrame(lines)
    print(out.round(4).to_string(index=False))
    out.to_csv(f"{OUT}/h3_shrunk_grid_summary.csv", index=False)


if __name__ == "__main__":
    if sys.argv[1] == "summary":
        summary()
    else:
        run(int(sys.argv[1]))
