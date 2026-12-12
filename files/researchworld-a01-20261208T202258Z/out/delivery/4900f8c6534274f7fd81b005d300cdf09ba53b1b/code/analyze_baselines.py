"""Summarise results/baselines_<board>.csv.gz -> results/baselines_summary.json and results/tables/baselines_<board>.csv.
Ratio = strategy cost / exact cost per (target, rule) (exact > 0 only). A strategy "below exact" beyond the numerical tolerance
(0.2% + 0.01 point; the evaluation tolerance of is_first is 1e-5 on the aggregate) would indicate a solver error: the count is reported."""
import json, numpy as np, pandas as pd
R = "/hutian/repo/results/"; S = ["uniform", "worst_first", "greedy", "random_k", "rival_bound"]
out = {}
for b in ("helm", "ollb"):
    d = pd.read_csv(R + f"baselines_{b}.csv.gz"); e = d.exact
    tol = 0.002 * e + 0.01
    rows = []
    for rule, g in d.groupby("rule", sort=False):
        pos = g.exact > 0.01
        r = dict(rule=rule, n=int(len(g)), n_exact_positive=int(pos.sum()))
        for s in S:
            ratio = (g[s] / g.exact)[pos]
            r[s + "_median_ratio"] = float(ratio.median()) if ratio.notna().any() else None
            r[s + "_max_ratio"] = float(ratio.max()) if ratio.notna().any() else None
            r[s + "_infeasible_share"] = float(g[s].isna().mean()) if s != "rival_bound" else None
            r[s + "_below_exact"] = int(((g[s] < g.exact - tol.loc[g.index]) & g[s].notna()).sum())
        r["greedy_within_1pct_share"] = float(((g.greedy - g.exact).abs() <= 0.01 * g.exact + 0.01).mean())
        r["random_k_feasible_share"] = float(g.random_k_feasible.mean())
        rows.append(r)
    T = pd.DataFrame(rows); T.to_csv(R + f"tables/baselines_{b}.csv", index=False)
    out[b] = dict(n_cases=int(len(d)), targets=int(d.target.nunique()), rules=list(d.rule.unique()),
                  below_exact_total=int(sum(T[s + "_below_exact"].sum() for s in S)), by_rule=rows)
json.dump(out, open(R + "baselines_summary.json", "w"), indent=1)
for b in out: print(b, "below_exact_total", out[b]["below_exact_total"]); print(pd.read_csv(R + f"tables/baselines_{b}.csv")[["rule"] + [s + "_median_ratio" for s in S] + ["greedy_within_1pct_share"]].round(2).to_string())
