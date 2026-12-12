"""Rank-rule summary: results/rule/*.csv -> results/tables/rule_claims.csv (all rows, with design and family) and rule_summary.csv (per dataset family x adversary).
Checks: one revision, unique (dataset, adv, nameA), witnesses verified, ranges."""
import glob, os
import numpy as np, pandas as pd

d = pd.concat([pd.read_csv(f, dtype={"snapshot": str}) for f in sorted(glob.glob("results/rule/*.csv"))], ignore_index=True)
assert not d.duplicated(["dataset", "adv", "nameA"]).any()
assert d.rev.nunique() == 1, d.rev.unique()
assert d.kstar.notna().sum() == d.verified.sum() and (d.verified.dropna() == True).all()
assert (d.rule_rank >= 1).all() and d.p_boot.dropna().between(0, 1).all() and (d.kstar.dropna() >= 1).all()
d["family"] = d.dataset.str.replace(r":.*", "", regex=True).str.replace(r"^(arena140k)$", r"\1", regex=True)
d.loc[d.dataset.str.startswith("mt_"), "family"] = d.dataset.str.extract(r"^(mt_\w+)")[0]
d["se_ratio"] = d.se_A_boot / d.se_A
d["boot_rank_differs"] = d.rule_rank_boot_full != d.rule_rank
d["worse_at_witness_boot"] = d.rule_rank_boot_after > d.rule_rank_boot_full
d["has_witness"] = d.kstar.notna()
d.to_csv("results/tables/rule_claims.csv", index=False)
g = d.groupby(["family", "adv"])
S = g.agg(models=("nameA", "count"), with_witness=("has_witness", "sum"), kstar_med=("kstar", "median"), eps_med=("eps", "median"),
          ratio_med=("ratio", "median"), z_med=("z", "median"), se_ratio_med=("se_ratio", "median"), boot_rank_differs=("boot_rank_differs", "mean"),
          worse_at_witness_boot=("worse_at_witness_boot", lambda x: x[d.loc[x.index, "has_witness"]].mean())).reset_index()
S.to_csv("results/tables/rule_summary.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(S.round(3).to_string(index=False)); print(len(d), "rows", d.dataset.nunique(), "datasets; rev", d.rev.iloc[0])
