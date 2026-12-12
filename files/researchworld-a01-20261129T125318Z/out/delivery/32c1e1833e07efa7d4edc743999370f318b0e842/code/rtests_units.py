"""R2c: paired depth ratio rule/mean under each price schedule (pts, sig, head, and convex pts2, sig2, head2).
   python code/rtests_units.py   -> results/tables/R2c_units_depth_ratio.csv
Per (board, cap, unit, rule): n paired targets, mean log(price_rule / price_mean) with family-cluster bootstrap CI, share of targets where the rule is cheaper,
and the median ratio.  Pairs enter when both prices are finite and > 1e-4 (as in R2b); `n_infeasible` counts targets where the rule or the mean is infeasible."""
import sys, numpy as np, pandas as pd
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from rtests import clusterboot, family
R = Path(__file__).parent.parent / "results"
BOARDS = ["helm57", "ollfine", "ollbbh24", "oll6raw"]
rows = []
for b in BOARDS:
    try: d = pd.read_csv(R / f"units_{b}.csv")
    except FileNotFoundError: continue
    d["fam"] = [family(t, b) for t in d.target]
    for (cap, unit), g in d.groupby(["cap", "unit"]):
        P = g.pivot_table(index=["target", "fam"], columns="rule", values="price", aggfunc="first").reset_index()
        S = g.pivot_table(index="target", columns="rule", values="status", aggfunc="first")
        for a in [r for r in P.columns if r not in ("target", "fam", "mean")]:
            ok = np.isfinite(P[a]) & np.isfinite(P["mean"]) & (P[a] > 1e-4) & (P["mean"] > 1e-4)
            with np.errstate(all="ignore"): lr = np.log(P[a] / P["mean"]).where(ok)
            m, lo, hi = clusterboot(lr, P.fam)
            rows.append(dict(board=b, cap=cap, unit=unit, rule=a, n=int(ok.sum()), n_infeasible=int((S[a] == "infeasible").sum()), mean_log_ratio=m, lo=lo, hi=hi,
                             median_ratio=float(np.exp(np.nanmedian(lr))) if ok.any() else np.nan,
                             share_rule_cheaper=float((P[a] < P["mean"])[ok].mean()) if ok.any() else np.nan))
out = pd.DataFrame(rows); out.to_csv(R / "tables" / "R2c_units_depth_ratio.csv", index=False)
out["sign"] = np.where(out.hi < 0, "cheaper", np.where(out.lo > 0, "dearer", "n.s."))
for (b, cap), g in out.groupby(["board", "cap"]):
    print(b, cap); print(g.pivot(index="rule", columns="unit", values="sign").to_string())
    print(g.pivot(index="rule", columns="unit", values="median_ratio").round(3).to_string())
