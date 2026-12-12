"""E8: the (rule, target, ceiling) cases of the common target set (30 models at mean-ranking positions 2..31) in which
first place is unreachable under a ceiling, and the cost inflation of the reachable ones relative to ceiling 100.
Usage: python failure_cases.py RESULTS   -> RESULTS/summary/failure_cases.csv, failure_summary.csv"""
import sys, os
import numpy as np, pandas as pd
R = sys.argv[1]
rows = []
for ds, caps in (("helm", ["best"]), ("olb", ["best", "g99", "gmax"])):
    base = pd.read_csv(os.path.join(R, f"main_{ds}_100.csv"))
    common = sorted(base[(base.rule == "mean") & (base.init_rank <= 31)].target)
    assert len(common) == 30
    b = base[base.target.isin(common)].set_index(["rule", "target"])
    for cap in caps:
        d = pd.read_csv(os.path.join(R, f"main_{ds}_{cap}.csv"))
        d = d[d.target.isin(common)].set_index(["rule", "target"])
        for (rule, t), r in d.iterrows():
            if (rule, t) not in b.index: continue
            r0 = b.loc[(rule, t)]
            rows.append(dict(dataset=ds, cap=cap, rule=rule, target=t, name=r["name"], init_rank_mean=int(base[(base.rule == "mean") & (base.target == t)].init_rank.iloc[0]),
                             feasible=bool(r.feasible), cost_cap=r.cost if r.feasible else np.nan, cost_100=r0.cost,
                             min_breadth_cap=r.min_breadth, min_breadth_100=r0.min_breadth,
                             cost_ratio=(r.cost / r0.cost) if r.feasible and r0.cost > 0 else np.nan))
F = pd.DataFrame(rows)
F.to_csv(os.path.join(R, "summary", "failure_cases.csv"), index=False)
g = F.groupby(["dataset", "cap", "rule"])
S = g.agg(targets=("target", "size"), infeasible=("feasible", lambda x: int((~x).sum())),
          share_infeasible=("feasible", lambda x: float((~x).mean())),
          median_cost_ratio_feasible=("cost_ratio", "median")).reset_index()
S.to_csv(os.path.join(R, "summary", "failure_summary.csv"), index=False)
print(S.round(2).to_string())
