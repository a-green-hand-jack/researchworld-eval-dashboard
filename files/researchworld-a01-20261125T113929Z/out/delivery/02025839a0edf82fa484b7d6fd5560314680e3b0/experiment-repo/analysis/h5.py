"""H5 (spillover). Usage: h5.py
Relative drop d = 1 - I_coupled / I_uncoupled per (target, rule, gamma, lam), over targets with I_uncoupled > 0.
(a) breadth-requiring rules (median, q_top, q_low; Borda/Copeland upper bound if the ord stage exists) vs the mean:
    paired difference of drops, block-bootstrap over targets (blocks of 10 status ranks).
(b) rule-order change: share of targets whose ranking of rules by cost differs coupled vs uncoupled
    (primary: a pairwise swap with >5% relative gap in both orderings; the unthresholded count is also reported; secondary: the cheapest rule changes). Ties in cost (|diff|<1e-9) are not swaps.
Borda/Copeland coupled costs are upper bounds (lift_to_cover), so their drops are lower bounds; they are reported separately and never used to
confirm 'drops more' unless the bounded drop already exceeds the mean's."""
import glob, itertools, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, SEED, boot_ci, rank_blocks

fs = glob.glob(f"{ROOT}/results/raw/spillcard_oll_s*.parquet")
d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
fo = glob.glob(f"{ROOT}/results/raw/spillord_oll_s*.parquet")
do = pd.concat([pd.read_parquet(f) for f in fo], ignore_index=True) if fo else pd.DataFrame()
assert d.verified.all(), "unverified cardinal spillover rows"
if len(do):
    do["ok"] = do.verified.astype(bool)
    d = pd.concat([d, do[do.ok]], ignore_index=True)
d = d[d.cost_uncoupled > 1e-9].copy()
d["drop"] = 1 - d.cost_coupled / d.cost_uncoupled
BREADTH = ["median", "q_top", "q_low"] + (["borda", "copeland"] if len(do) else [])
MAT = 0.05   # a swap counts only if both orderings differ by >5% relative (the weighted mean and the mean are near-ties by construction)
out, ords = [], []
for (g, lam), sub in d.groupby(["gamma", "lam"]):
    P = sub.pivot_table(index=["target", "status_rank"], columns="rule", values="drop")
    C = sub.pivot_table(index=["target", "status_rank"], columns="rule", values="cost_coupled")
    U = sub.pivot_table(index=["target", "status_rank"], columns="rule", values="cost_uncoupled")
    for r in BREADTH:
        if r not in P: continue
        diff = (P[r] - P["mean"]).dropna()
        e, lo, hi = boot_ci(diff.values, np.mean, blocks=rank_blocks(diff.index.get_level_values("status_rank").values))
        out.append(dict(gamma=g, lam=lam, rule=r, n=len(diff), drop_rule_med=P[r].median(), drop_mean_med=P["mean"].median(),
                        diff_mean=e, ci_lo=lo, ci_hi=hi, share_rule_drops_more=float((diff > 0).mean()),
                        bound_only=r in ("borda", "copeland")))
    for label, cols in (("cardinal", ["official", "mean", "median", "q_top", "q_low"]),
                        ("all", [c for c in ["official", "mean", "median", "q_top", "q_low", "borda", "copeland"] if c in P])):
        Cc, Uu = C[cols].dropna(), U[cols].dropna()
        ix = Cc.index.intersection(Uu.index)
        swap, swap0 = [], []
        cheap = []
        for t in ix:
            c, u = Cc.loc[t].values, Uu.loc[t].values
            rel = lambda x, i, j: abs(x[i] - x[j]) / max(x[i], x[j], 1e-12)
            sw = any((c[i] - c[j]) * (u[i] - u[j]) < 0 and rel(c, i, j) > MAT and rel(u, i, j) > MAT
                     for i, j in itertools.combinations(range(len(cols)), 2))
            sw0 = any((c[i] - c[j]) * (u[i] - u[j]) < 0 for i, j in itertools.combinations(range(len(cols)), 2))
            swap0.append(sw0); swap.append(sw); cheap.append(cols[int(np.argmin(c))] != cols[int(np.argmin(u))])
        blocks = rank_blocks(ix.get_level_values("status_rank").values)
        e, lo, hi = boot_ci(np.array(swap, float), np.mean, blocks=blocks)
        ords.append(dict(gamma=g, lam=lam, set=label, n=len(ix), order_change=e, any_swap_unthresholded=float(np.mean(swap0)), ci_lo=lo, ci_hi=hi, cheapest_changes=float(np.mean(cheap))))
o = pd.DataFrame(out); r = pd.DataFrame(ords)
o.to_csv(f"{ROOT}/results/tables/h5_drops.csv", index=False); r.to_csv(f"{ROOT}/results/tables/h5_order.csv", index=False)
pd.set_option("display.width", 220)
print(o.round(3).to_string()); print(r.round(3).to_string())
