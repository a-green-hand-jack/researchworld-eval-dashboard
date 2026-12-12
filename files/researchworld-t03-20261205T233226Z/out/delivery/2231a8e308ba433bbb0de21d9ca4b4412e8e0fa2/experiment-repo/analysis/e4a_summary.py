"""E4a summary (DESIGN.md 7.1): operating point vs non-additivity over the 18 synthetic cells.
usage: SHAPSTAB_WORK=/hutian/work_synth e4a_summary.py -> results/e4a_cells.csv, results/e4a_association.csv (needs summarize.py run with SHAPSTAB_OUT=results/synth)"""
import os, sys, glob
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts")); sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from nonadditivity import additive_r2
from e4a_synth import make_model, D

WORK = os.environ["SHAPSTAB_WORK"]
OUT = os.path.join(os.path.dirname(__file__), "..", "results")


def main():
    op = pd.read_csv(f"{OUT}/synth/operating_points.csv")
    op = op[(op.tau == 0.9) & (op.set == "pop")]
    rows = []
    for kind in sorted(op.model.unique()):
        rho100, seed = int(kind[1:4]), int(kind[5:])
        X = np.random.default_rng(40_000 + seed).standard_normal((2000, D))
        na = 1 - additive_r2(X, make_model(seed, rho100 / 100)(X), np.zeros(D, bool))
        z = np.load(f"{WORK}/tables/synth_{kind}_0_200.npz"); V, PHI = z["V"][:100], z["PHI"][:100]
        main_eff = np.stack([V[:, 1 << i] - V[:, 0] for i in range(D)], 1)
        inter = (((PHI - main_eff) ** 2).sum(1) / (PHI ** 2).sum(1)).mean()
        rows.append((kind, rho100 / 100, seed, na, inter))
    cells = pd.DataFrame(rows, columns=["model", "rho", "seed", "nonadd_1mR2", "mean_interaction_share"])
    m = op.merge(cells, on="model")
    m = m.assign(op_ii_budget=m.op_ii_m.where(m.op_ii_m > 0), op_stable_budget=m.op_stable_m.where(m.op_stable_m > 0))
    m.drop(columns=["set", "dataset", "op_ii_m", "op_stable_m"]).rename(columns={"est": "estimator_code"}).to_csv(f"{OUT}/e4a_cells.csv", index=False)
    rng = np.random.default_rng(7); res = []
    for (e, c), g in m[m.claim.isin(["top1", "top3set", "rank3rbo", "sign"])].groupby(["est", "claim"]):
        g = g[g.op_ii_budget.notna()]
        if len(g) < 6 or g.op_ii_budget.nunique() < 2:
            res.append((e, c, len(g), np.nan, np.nan, np.nan, False)); continue
        y = np.log2(g.op_ii_budget.values); x = g.nonadd_1mR2.values; r = spearmanr(x, y)[0]
        bs = []
        for _ in range(2000):
            i = rng.integers(0, len(g), len(g))
            if x[i].std() > 0 and y[i].std() > 0:
                bs.append(spearmanr(x[i], y[i])[0])
        lo, hi = np.nanpercentile(bs, [2.5, 97.5])
        res.append((e, c, len(g), r, lo, hi, bool(lo > 0 and r >= 0.5)))
    pd.DataFrame(res, columns=["estimator_code", "claim", "n_cells_op_reached", "spearman_nonadd_vs_log2op", "ci_lo", "ci_hi", "supported"]).to_csv(f"{OUT}/e4a_association.csv", index=False)
    print(pd.DataFrame(res).round(3).to_string())
    print(m[(m.est == "perm") & (m.claim == "top1")].groupby("rho").op_ii_budget.agg(["mean", "min", "max"]))
    print(m[(m.est == "perm") & (m.claim == "top3set")].groupby("rho").op_ii_budget.agg(["mean", "min", "max"]))


if __name__ == "__main__":
    main()
