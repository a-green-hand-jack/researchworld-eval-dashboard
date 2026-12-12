"""results/release/rule_pairwise.csv: for every pair of rules (A, B) the number of primary cells in which A is cheaper than B.
A cell = condition x gamma x cost space of the primary set of the Brief (rule_ranks.csv, `primary` = True): OLL headline top-100, headline top-40, sigma N20, N100, IQR, ceiling b at
gamma 1, 2, 4 (score) and the logit condition at gamma 1, 2 = 20 cells; HELM has no N100 = 17 cells. A cell enters a pair only if both rules were run in it (the geometric mean and the power means have no logit cells, so their pairs have 18 OLL / 15 HELM cells; the share metric has no logit cells: 18 OLL). `metric` median_price: A is cheaper when its median I*_1 is smaller (infeasible targets count as +inf, so two rules with an infinite median tie);
`metric` share_inside_p95_gain (OLL): A is cheaper when a larger share of targets stays inside the p95 gain. `n_tie` counts equal values. The cells are not independent (the same targets and the same grids
underlie every condition), so this is a descriptive tabulation, not a test: it says how often the order holds across the conditions the study varied, not how sure the order is. `rank_set` full only."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT

d = pd.read_csv(f"{ROOT}/results/release/rule_ranks.csv")
d = d[(d.rank_set == "full") & d.primary.astype(bool)]
rows = []
for (lb, metric), x in d.groupby(["leaderboard", "metric"]):
    x = x.assign(cell=x.condition + "|g" + x.gamma.astype(str) + "|" + x.cost_space)
    piv = x.pivot_table(index="cell", columns="rule", values="value", aggfunc="first")
    sign = -1.0 if metric == "share_inside_p95_gain" else 1.0   # cheaper = smaller price, larger share
    rules = list(piv.columns)
    for a in rules:
        for b in rules:
            if a == b:
                continue
            ok = piv[a].notna() & piv[b].notna()
            va, vb = sign * piv.loc[ok, a].values, sign * piv.loc[ok, b].values
            rows.append(dict(leaderboard=lb, metric=metric, rule_a=a, rule_b=b, n_cells=int(ok.sum()), n_a_cheaper=int((va < vb).sum()), n_b_cheaper=int((va > vb).sum()),
                             n_tie=int((va == vb).sum()), a_cheaper_in_all=bool((va < vb).all()), cell_definition="primary condition x gamma x cost space (see rule_pairwise.py)"))
out = pd.DataFrame(rows)
out.to_csv(f"{ROOT}/results/release/rule_pairwise.csv", index=False)
q = out[(out.leaderboard == "oll_results") & (out.metric == "median_price")]
for a, b in [("median", "mean"), ("median", "official"), ("median", "pm2"), ("borda", "mean"), ("borda", "official"), ("borda", "pm2"), ("borda", "q_top"), ("borda", "min"), ("median", "borda")]:
    r = q[(q.rule_a == a) & (q.rule_b == b)]
    if r.empty:     # a rule not run (reduced mode has no Borda or Copeland)
        continue
    r = r.iloc[0]
    print(a, "cheaper than", b, f"{r.n_a_cheaper}/{r.n_cells}", "ties", r.n_tie)
