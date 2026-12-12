"""Merge the Ibex capacity-sweep outputs into results/e2_capacity.csv and apply the reading rule pinned in DESIGN v4-A.
Inputs: <dir>/cap_*.csv (main job per dataset; the alphafold file holds the HGB and RF rows) and <mlpdir>/cap_alphafold_mlp.csv
(RC7 rerun; MLP rows of the main alphafold job never ran).  Usage: python3 scripts/summarize_e2_capacity.py /hutian/cap/out /hutian/cap2/out"""
import sys, glob
import numpy as np, pandas as pd

main, mlpd = sys.argv[1], sys.argv[2]
parts = [pd.read_csv(f) for f in sorted(glob.glob(f"{main}/cap_*.csv"))]
mlp = pd.read_csv(f"{mlpd}/cap_alphafold_mlp.csv")
d = pd.concat([p for p in parts if not (p.learner == "mlp").any()] + [mlp], ignore_index=True)
d["rung_order"] = d.groupby(["dataset", "learner"]).cumcount()
assert not d.duplicated(["dataset", "learner", "rung"]).any()
d.drop(columns="rung_order").to_csv("results/e2_capacity.csv", index=False)

rows = []
for (ds, ln), g in d.groupby(["dataset", "learner"], sort=False):
    g = g.reset_index(drop=True)  # ladder order = capacity order
    b = g.Vr_over_sigma2.idxmax(); best = g.loc[b]
    top2 = g.iloc[-2:]
    within = bool(((top2.Vr_over_sigma2 >= best.ci_lo) & (top2.Vr_over_sigma2 <= best.ci_hi)).all())
    top_is_best = b >= len(g) - 2
    if within and best.Vr_over_sigma2 < 0.03: cls = "flat (rule)"
    elif top_is_best: cls = "still rising (rule)"
    else: cls = "peaks below the top rungs, declines (outside the two pinned outcomes)"
    rows.append(dict(dataset=ds, learner=ln, n_rungs=len(g), best_rung=best.rung, best_Vr=best.Vr_over_sigma2, best_ci_lo=best.ci_lo,
                     best_ci_hi=best.ci_hi, top_rung=g.rung.iloc[-1], top_Vr=g.Vr_over_sigma2.iloc[-1], top_ci_hi=g.ci_hi.iloc[-1],
                     max_ci_upper_all_rungs=g.ci_hi.max(), top2_within_best_ci=within, top_is_best=top_is_best, reading=cls))
s = pd.DataFrame(rows); s.to_csv("results/e2_capacity_summary.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30)
print(s[["dataset", "learner", "best_rung", "best_Vr", "best_ci_hi", "top_rung", "top_Vr", "max_ci_upper_all_rungs", "reading"]].to_string())
