"""E5 summary: naive developers vs the exact optimum on HELM (paired per target x rule x B).
Usage: analyze_e5.py E5_CSV OUT_CSV [E1_HELM_CSV].  Per rule x B x policy: n targets (not already first under the rule, feasible), success share,
median tasks touched / exact breadth, median depth / exact depth (successful runs only), and the share of targets where the policy attains the
exact breadth.  Targets already first (own_rank = 1 in E1_HELM_CSV, default results/e1_helm.csv next to E5_CSV) are dropped: their exact depth is
the tie margin, not a price.  *_lo / *_hi: wider of the incumbent- and family-clustered 95% percentile bootstrap CIs of the cell medians (means for
success / share_exact_k), resampling targets."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb.stats import wide_ci
from ltb.families import helm_family
d = pd.read_csv(sys.argv[1])
e1 = pd.read_csv(sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(sys.argv[1]), "e1_helm.csv"))
e1 = e1[["target", "rule", "own_rank", "leader"]].drop_duplicates(["target", "rule"])
d = d.merge(e1, on=["target", "rule"], how="left")
assert d.own_rank.notna().all(), "E5 rows without an E1 row"
d = d[d.own_rank > 1]
def ci(g, col, stat):
    v = g[col].values.astype(float); ok = np.isfinite(v)
    if ok.sum() < 3: return np.nan, np.nan
    _, lo, hi = wide_ci(v[ok], g.leader.values[ok], np.array([helm_family(t) for t in g.target.values[ok]]), stat, n=1000)
    return lo, hi
rows = []
for (rule, B, pol), g in d.groupby(["rule", "B", "policy"]):
    ok = g[g.success > 0].copy()
    ok["kr"] = ok.k / ok.exact_k; ok["dr"] = ok.depth / ok.exact_depth.clip(lower=1e-3); ok["ex"] = (ok.k <= ok.exact_k + 1e-9).astype(float)
    g = g.copy(); g["succ"] = g.success
    r = dict(rule=rule, B=B, policy=pol, n=len(g), success=g.success.mean(), med_k=ok.k.median(), med_exact_k=g.exact_k.median(),
             med_k_ratio=ok.kr.median(), med_depth=ok.depth.median(), med_exact_depth=g.exact_depth.median(),
             med_depth_ratio=ok.dr.median(), share_exact_k=ok.ex.mean())
    r["success_lo"], r["success_hi"] = ci(g, "succ", np.mean)
    r["med_k_ratio_lo"], r["med_k_ratio_hi"] = ci(ok, "kr", np.median)
    r["med_depth_ratio_lo"], r["med_depth_ratio_hi"] = ci(ok, "dr", np.median)
    r["share_exact_k_lo"], r["share_exact_k_hi"] = ci(ok, "ex", np.mean)
    rows.append(r)
pd.DataFrame(rows).round(3).to_csv(sys.argv[2], index=False)
