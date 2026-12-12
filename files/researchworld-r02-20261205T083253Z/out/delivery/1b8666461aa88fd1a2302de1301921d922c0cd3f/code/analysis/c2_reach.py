"""C2 mechanism (story-repo request): does the ranking flip between measures track how often regions reach the simplex boundary?
Merges results/claims/C2_size.csv (paired log-volume ratio to split-L2 under Lebesgue / Fisher-Rao / Aitchison measure, stratum 'all') with results/boundary_reach.csv
(share of calibrated regions whose score ball reaches a face of the simplex) per cell x method, and tests the association.
Outputs: results/claims/C2_reach_vs_flip.csv (one row per cell x method), results/claims/C2_reach_association.csv (summary statistics, with their definition).
A row is a *disagreement* when the log-ratios under two measures have opposite signs and at least one exceeds the margin 0.1 in absolute value; `spread_leb_ait` = dlv_leb - dlv_ait."""
import numpy as np, pandas as pd
from scipy.stats import spearmanr
MARGIN = 0.1
s = pd.read_csv("results/claims/C2_size.csv"); s = s[s.stratum == "all"]
r = pd.read_csv("results/boundary_reach.csv")
d = s.merge(r[["cell", "method", "reach_frac_sizepoints", "reach_frac_sizepoints_se", "reach_frac_alltest", "aitchison_is_lower_bound", "median_nearest_face_score_over_threshold"]], on=["cell", "method"])
d = d[d.method != "split-L2"].copy()
# s0.5 / s1.5 are the same configurations as ks_k20_s0.5 / ks_k20_s1.5 (same D, kappa, s, seed; identical results): count each configuration once (the name without the ks_ prefix is kept)
d = d.sort_values("cell", key=lambda c: c.str.startswith("ks_")).drop_duplicates(["D", "kappa", "s", "mis", "law", "het", "count_m", "n_cal", "alpha", "method"]).sort_values(["cell", "method"])
def disagree(a, b): return a.notna() & b.notna() & (np.sign(a) != np.sign(b)) & ((a.abs() > MARGIN) | (b.abs() > MARGIN))   # undefined (ESS filter removed all pairs) is not a disagreement
d["disagree_leb_ait"] = disagree(d.dlv_leb, d.dlv_ait); d["disagree_leb_fr"] = disagree(d.dlv_leb, d.dlv_fr); d["disagree_fr_ait"] = disagree(d.dlv_fr, d.dlv_ait)
d["abs_spread_leb_ait"] = d.spread_leb_ait.abs()
d.to_csv("results/claims/C2_reach_vs_flip.csv", index=False)
rows = []
def add(name, x, y, note):
    ok = x.notna() & y.notna(); rho, p = spearmanr(x[ok], y[ok]) if ok.sum() > 3 else (np.nan, np.nan)
    rows.append(dict(statistic=name, n_rows=int(ok.sum()), spearman_rho=rho, p_value=p, note=note))
for lab, sub in (("all methods", d), ("excluding split-Ait (its reach is only a lower bound)", d[~d.method.isin(["split-Ait"])])):
    add(f"reach_frac_sizepoints vs |dlv_leb - dlv_ait| [{lab}]", sub.reach_frac_sizepoints, sub.abs_spread_leb_ait, "rows = cell x method (not L2)")
    add(f"reach_frac_sizepoints vs dlv_leb - dlv_ait [{lab}]", sub.reach_frac_sizepoints, sub.spread_leb_ait, "signed")
    flipped = sub.disagree_leb_ait.astype(float)
    rows.append(dict(statistic=f"mean reach among rows with / without a Leb-vs-Ait disagreement [{lab}]", n_rows=len(sub), spearman_rho=np.nan, p_value=np.nan,
                     note=f"with: {sub[sub.disagree_leb_ait].reach_frac_sizepoints.mean():.3f} (n={int(flipped.sum())}); without: {sub[~sub.disagree_leb_ait].reach_frac_sizepoints.mean():.3f} (n={int((1-flipped).sum())})"))
pd.DataFrame(rows).to_csv("results/claims/C2_reach_association.csv", index=False)
print(pd.DataFrame(rows).to_string())
# per-cell view (story-repo#6): reach of the split-L2 / TV / Hellinger / KL regions next to the paired log-volume ratios and the number of method rows with a measure disagreement
cell = d.pivot_table(index="cell", columns="method", values="reach_frac_sizepoints")[["split-TV", "split-Hel", "split-KL", "split-LNL2"]].add_prefix("reach_")
cell = cell.join(d.groupby("cell").agg(boundary_mass_min_mu_lt_0p02=("pop_frac_min_mu_lt_0p02", "first"), D=("D", "first"), kappa=("kappa", "first"), s=("s", "first"), mis=("mis", "first"),
                                       n_method_rows=("method", "size"), n_disagree_leb_ait=("disagree_leb_ait", "sum"), n_disagree_leb_fr=("disagree_leb_fr", "sum"), n_disagree_fr_ait=("disagree_fr_ait", "sum")))
l2 = pd.read_csv("results/boundary_reach.csv"); l2 = l2[l2.method == "split-L2"].set_index("cell")
cell["reach_split-L2"] = l2.reach_frac_sizepoints; cell["reach_split-L2_se"] = l2.reach_frac_sizepoints_se
for k in ("leb", "fr", "ait"): cell[f"dlv_{k}_Hel"] = d[d.method == "split-Hel"].set_index("cell")[f"dlv_{k}"]
cell.reset_index().to_csv("results/claims/C2_reach_by_cell.csv", index=False)
