"""results/release/rule_stability.csv: from rule_ranks.csv, per leaderboard x metric x rank set x rule, how stable the rule's rank is over the primary condition set
(headline top-100 and top-40, sigma_N20/N100/iqr, ceiling_b, saturation_logit; gamma 1, 2, 4; logit gamma 1, 2 only). `full` uses score-space cells only
(the logit grid has fewer rules), `core_card` uses every primary cell.
rank_best/rank_worst: best/worst point rank over the primary cells (ties unfavourable to the statement). `k_cheapest_stable`: smallest k such that "the rule is among the
k cheapest" holds in every primary cell (= worst rank); `k_dearest_stable`: smallest k such that "among the k dearest" holds in every primary cell (= n_ranked - best rank + 1).
For `share_inside_p95_gain` rank 1 = largest share inside the p95 gain ('cheapest' = most often inside). `secondary_breaks` lists secondary cells (condition:gamma) where the rule
is NOT among the k_cheapest_stable cheapest (resp. k_dearest_stable dearest) of that cell; the statement is stable only if it is empty (spillover has 4 rules, so k is read relative to n_ranked)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT

d = pd.read_csv(f"{ROOT}/results/release/rule_ranks.csv")
d["cell"] = d.condition + ":" + d.gamma.map(lambda g: f"{g:g}")
rows = []
for (lb, metric, rset), x in d.groupby(["leaderboard", "metric", "rank_set"]):
    prim = x[x.primary & ((x.cost_space == "score") | (rset == "core_card"))]
    sec = x[~x.primary & ((x.cost_space == "score") | (rset == "core_card"))]
    if rset == "full":       # restrict the primary cells to those that ranked the complete rule set of the board (ordinals present)
        nmax = prim.groupby("condition").n_ranked.max().max()
        prim = prim[prim.n_ranked == nmax]; sec = sec[sec.n_ranked == nmax]
    for rule, p in prim.groupby("rule"):
        n = int(p.n_ranked.max()); best, worst = p.rank_best.min(), p.rank_worst.max()
        kc, kd = int(worst), int(n - best + 1)
        s = sec[sec.rule == rule]
        brk_c = s[s.rank_worst > kc]; brk_d = s[(s.n_ranked - s.rank_best + 1) > kd]
        rows.append(dict(leaderboard=lb, metric=metric, rank_set=rset, rule=rule, n_ranked=n, n_primary_cells=len(p), n_secondary_cells=len(s),
                         rank_best=best, rank_worst=worst, rank_median=float(p["rank"].median()),
                         k_cheapest_stable=kc, k_dearest_stable=kd,
                         secondary_breaks_cheapest=";".join(brk_c.cell), secondary_breaks_dearest=";".join(brk_d.cell)))
out = pd.DataFrame(rows).sort_values(["leaderboard", "metric", "rank_set", "rank_median"])
out.to_csv(f"{ROOT}/results/release/rule_stability.csv", index=False)
pd.set_option("display.width", 250)
print(out.drop(columns=["n_secondary_cells"]).to_string())
