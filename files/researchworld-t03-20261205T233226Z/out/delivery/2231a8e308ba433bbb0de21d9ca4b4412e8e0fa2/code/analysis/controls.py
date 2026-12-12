"""Sensitivity controls for the association claims H2 (real cells) and E4a (synthetic cells). usage: controls.py -> results/controls.csv
H2 (12 real cells: dataset x model): Spearman between model non-additivity (1-R^2) and log2 operating point, recomputed under
  tau in {0.8, 0.9, 0.95} (operating point of the share rule), the conservative operating point (share lower bound >= 0.90), leave-one-dataset-out (9 cells),
  leave-one-model-class-out (9 cells).
E4a (18 synthetic cells: 6 interaction strengths x 3 seeds, tau = 0.9): leave-one-rho-out (15 cells), leave-one-seed-out (12 cells).
Point estimates only: rho = Spearman; 'ge_0.5' = rho >= 0.5 (the point-estimate half of the DESIGN rule; the interval half is in h2_cells.csv / e4a_association.csv for the primary setting).
No interval is given for a leave-one-out row: it is a stability check of the point estimate, not an inference. Cells where the operating point is not reached are dropped, n_cells says how many remain."""
import os
import numpy as np, pandas as pd
from scipy.stats import spearmanr

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
CLAIMS = ("top1", "topk3", "rbo", "sign")


def rho(x, y):
    if len(x) < 4 or np.std(x) == 0 or np.std(y) == 0:
        return np.nan
    return float(spearmanr(x, y)[0])


def main():
    op = pd.read_csv(f"{RES}/operating_points_tidy.csv")
    na = pd.read_csv(f"{RES}/h2_model_nonadd.csv")
    op = op[(op.instance_set == "population") & (op.estimand == "vs_reference") & op.claim.isin(CLAIMS)].merge(na, on=["dataset", "model"])
    op = op[op.dataset.isin(["pima", "acs", "german"])]
    rows = []
    for (e, c), g0 in op.groupby(["estimator", "claim"]):
        def add(setting, g, col):
            g = g[g[col].notna()]
            rows.append(dict(analysis="H2", estimator=e, claim=c, setting=setting, n_cells=len(g),
                             spearman=rho(g.nonadd_1mR2.values, np.log2(g[col].values)) if len(g) else np.nan))
        for tau in (0.8, 0.9, 0.95):
            add(f"tau={tau}", g0[g0.tau == tau], "op_ii_budget")
        g9 = g0[g0.tau == 0.9]
        add("tau=0.9 conservative (share lower bound >= 0.90)", g9, "op_ii_budget_conservative")
        for ds in ("pima", "acs", "german"):
            add(f"tau=0.9 leave out dataset {ds}", g9[g9.dataset != ds], "op_ii_budget")
        for m in sorted(g9.model.unique()):
            add(f"tau=0.9 leave out model {m}", g9[g9.model != m], "op_ii_budget")
    ec = pd.read_csv(f"{RES}/e4a_cells.csv")
    cmap = {"top1": "top1", "topk3": "top3set", "rbo": "rank3rbo", "sign": "sign"}
    for (e, c), g in ec.groupby(["estimator_code", "claim"]):
        if c not in cmap.values():
            continue
        g = g[g.op_ii_budget.notna()]
        def add(setting, h):
            rows.append(dict(analysis="E4a", estimator=e, claim=c, setting=setting, n_cells=len(h),
                             spearman=rho(h.nonadd_1mR2.values, np.log2(h.op_ii_budget.values)) if len(h) else np.nan))
        add("all cells", g)
        for r in sorted(g.rho.unique()):
            add(f"leave out interaction strength rho={r}", g[g.rho != r])
        for s in sorted(g.seed.unique()):
            add(f"leave out seed {s}", g[g.seed != s])
    out = pd.DataFrame(rows)
    out["ge_0.5"] = out.spearman >= 0.5
    out.to_csv(f"{RES}/controls.csv", index=False)
    print(out.groupby(["analysis", "estimator", "claim"]).agg(n=("spearman", "size"), min=("spearman", "min"), max=("spearman", "max"), n_ge_half=("ge_0.5", "sum")).to_string())


if __name__ == "__main__":
    main()
