"""R6: price of first place under benchmark-specific caps (calibrated by parent-size bucket) vs the uniform budget of the same mean.
   python code/rtests_calibcap.py -> results/tables/R6_calibrated_caps.csv
Per (board, q, rule, variant): top-30 targets, feasible share, median and IQR of breadth/m and of depth among feasible targets."""
import numpy as np, pandas as pd
from pathlib import Path
R = Path(__file__).parent.parent / "results"
rows = []
for b in ["oll6raw", "ollbbh24", "ollfine"]:
    d = pd.read_csv(R / f"calibcap_{b}.csv"); d["kfrac"] = d.breadth / d.m
    d["kind"] = np.where(d.variant.str.startswith("calib"), "calibrated", "uniform_matched")
    for (q, kind, rule), g in d.groupby(["q", "kind", "rule"]):
        f = g[g.feasible]; qs = lambda s: np.nanquantile(s, [.25, .5, .75]) if len(s) else [np.nan] * 3
        rows.append(dict(board=b, q=q, kind=kind, rule=rule, n=len(g), feasible_share=g.feasible.mean(), n_limit=int((g.status == "limit").sum()),
                         kfrac_q25=qs(f.kfrac)[0], kfrac_med=qs(f.kfrac)[1], kfrac_q75=qs(f.kfrac)[2],
                         depth_q25=qs(f.depth)[0], depth_med=qs(f.depth)[1], depth_q75=qs(f.depth)[2], mean_budget=g.mean_budget.mean()))
out = pd.DataFrame(rows); out.to_csv(R / "tables" / "R6_calibrated_caps.csv", index=False)
for b, g in out.groupby("board"):
    print(b); print(g.pivot_table(index="rule", columns=["q", "kind"], values="feasible_share").round(2).to_string())
    print(g.pivot_table(index="rule", columns=["q", "kind"], values="kfrac_med").round(2).to_string())
