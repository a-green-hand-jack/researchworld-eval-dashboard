"""Certified lower bounds on k* for the 6-model MT-Bench designs (results/e1_certify/*.csv, from scripts/e1_certify.py).
Writes results/tables/e1_certify_summary.csv (per design x adversary x claim type) and e1_certify_overall.csv (per adversary).
lb is a proved lower bound on the exact k* of the claim, k_ub the verified-witness upper bound from E2; lb == k_ub means k* is exact.
lb/ub is only meaningful where the claim holds on the data (k_ub finite)."""
import glob, os
import numpy as np, pandas as pd

fs = sorted(glob.glob("results/e1_certify/*.csv"))
if not fs:
    raise SystemExit("no results/e1_certify/*.csv")
df = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
df["exact"] = df.status == "certified_optimal"
df["design"] = df.dataset


def agg(g):
    return pd.Series(dict(
        n_claims=len(g), n_exact=int(g.exact.sum()), frac_exact=g.exact.mean(),
        median_lb_over_ub=g.lb_over_ub.median(), mean_lb_over_ub=g.lb_over_ub.mean(),
        median_gap=g.gap.median(), median_k_ub=g.k_ub.median(), median_lb=g.lb.median(),
        median_seconds=g.seconds.median()))


os.makedirs("results/tables", exist_ok=True)
s = df.groupby(["design", "adv", "type"]).apply(agg, include_groups=False).reset_index()
s.to_csv("results/tables/e1_certify_summary.csv", index=False)
o = df.groupby(["adv"]).apply(agg, include_groups=False).reset_index()
o.insert(0, "n_designs", df.groupby("adv").design.nunique().values)
o.to_csv("results/tables/e1_certify_overall.csv", index=False)
print(o.round(3).to_string(index=False))
print(df.groupby(["adv", "type"]).apply(agg, include_groups=False).round(3).to_string())
