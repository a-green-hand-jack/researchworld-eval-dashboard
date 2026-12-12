"""Per-design coverage of the bootstrap interval of k* (E2b): share of supported claims covered by the bootstrap whose point k*
lies inside [k_lo, k_hi] (`share_inside`; the interval is for the iterative-influence budget, k_star is the best of three solvers, so
k_star below k_lo is possible; `share_iter_point_inside` uses the iterative point value `k_greedy_point` itself). E2b covers no category unit: the
expert and model-judge claims are those of full MT-Bench human / GPT-4 and their two turn subsets (overlapping). Writes results/tables/e2b_coverage.csv, one row per (adversary, claim set, design).
claim sets: `all` = every dataset/subset of e2_claims.csv (full MT-Bench, its turn subsets and the eight category units, Arena
language subsets, ...), `independent_units` = Arena-55k, Arena-140k, the eight MT-Bench categories and single NBA seasons (F2/T3 set).
usage: python3 code/analysis/e2b_coverage.py"""
import os
import numpy as np
import pandas as pd

R = os.path.join(os.path.dirname(__file__), "..", "..", "results", "tables")
d = pd.read_csv(os.path.join(R, "e2_claims.csv"), keep_default_na=False, na_values=[""], low_memory=False)
d["sup"] = d.supported.astype(bool) & (d.z > 0)
d = d[d.k_lo.notna() & d.sup]
ind = d.dataset.isin(["arena55k", "arena140k"]) | d.dataset.str.contains("cat=") | (d.family == "nba")
d["inside_iter"] = (d.k_greedy_point >= d.k_lo) & (d.k_greedy_point <= d.k_hi)
d["inside"] = (d.k_star >= d.k_lo) & (d.k_star <= d.k_hi)
d["rel_lo"], d["rel_hi"] = d.k_lo / d.k_star, d.k_hi / d.k_star
rows = []
for name, x in [("all", d), ("independent_units", d[ind])]:
    for (adv, des), g in x.groupby(["adv", "design"]):
        rows.append(dict(adv=adv, claim_set=name, design=des, n_claims=len(g), n_datasets=g.dataset.nunique(),
                         n_pair=int((g.claim_type == "pair").sum()), n_nonpair=int((g.claim_type != "pair").sum()),
                         share_inside=g.inside.mean(), n_inside=int(g.inside.sum()), share_iter_point_inside=g.inside_iter.mean(),
                         share_above_hi=(g.k_star > g.k_hi).mean(), share_below_lo=(g.k_star < g.k_lo).mean(),
                         median_lo_over_k=g.rel_lo.median(), median_hi_over_k=g.rel_hi.median(),
                         datasets=";".join(sorted(g.dataset.unique())) if g.dataset.nunique() <= 12 else "many"))
    rows.append(dict(adv="remove", claim_set=name, design="all", n_claims=int(((x.adv == "remove")).sum()),
                     n_datasets=x.dataset.nunique(), share_inside=x[x.adv == "remove"].inside.mean(),
                     n_inside=int(x[x.adv == "remove"].inside.sum())))
out = pd.DataFrame(rows)
out.to_csv(os.path.join(R, "e2b_coverage.csv"), index=False)
print(out.drop(columns="datasets").round(3).to_string())
