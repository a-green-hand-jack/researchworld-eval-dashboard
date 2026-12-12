"""E10 summary: observed ratios against the light-tailed reference (experiment-repo#7).
Reads results/e10/*.csv (per-claim influence moments and reference budgets, scripts/e10_light_tail.py) and results/tables/e2_claims.csv;
restricts to the supported pair claims of the independent units (Arena-55k, Arena-140k, MT-Bench question categories, NBA seasons) with z > 0, the
set of F2/T3. Writes results/tables/e10_claims.csv (one row per claim and adversary) and e10_light_tail.csv (medians per design and adversary).
Ratios are k/(z sqrt n) with the claim's own cluster-bootstrap z: observed exact witness k*, observed first-order budget k_fo, reference budgets
under Gaussian and Laplace influences with the claim's own mean and variance."""
import glob, os
import numpy as np, pandas as pd

e2 = pd.read_csv("results/tables/e2_claims.csv", keep_default_na=False, na_values=[""], low_memory=False)
e2 = e2[e2.dataset.isin(["arena55k", "arena140k"]) | e2.dataset.str.contains("cat=") | (e2.family == "nba")]
e2 = e2[(e2.claim_type == "pair") & e2.supported & (e2.z > 0) & (e2.k_star > 0)]
e10 = pd.concat([pd.read_csv(f, keep_default_na=False, na_values=[""]) for f in sorted(glob.glob("results/e10/*.csv"))])
key = ["dataset", "adv", "A", "B"]
assert not e10.duplicated(key).any()
m = e2[key + ["design", "family", "z", "n", "k_star", "kfo"]].merge(e10[key + ["mu", "sigma", "excess_kurtosis", "kfo", "k_gauss", "k_laplace"]],
                                                                  on=key, how="left", suffixes=("", "_e10"))
assert m.k_gauss.notna().all(), f"{int(m.k_gauss.isna().sum())} claims without reference"
assert np.allclose(m.kfo.fillna(-1).replace(np.inf, 1e18), m.kfo_e10.fillna(-1).replace(np.inf, 1e18), rtol=1e-6), "first-order budget differs from E2"
sc = m.z * np.sqrt(m.n)
for c in ["k_star", "kfo", "k_gauss", "k_laplace"]:
    m["r_" + c] = m[c] / sc
m["gauss_over_obs"] = m.k_gauss / m.k_star
m.to_csv("results/tables/e10_claims.csv", index=False)
rows = []
for (adv, des), g in list(m.groupby(["adv", "design"])) + [((a, "all"), x) for a, x in m.groupby("adv")]:
    fin = np.isfinite(g.kfo)
    rows.append(dict(adv=adv, design=des, n_claims=len(g), n_datasets=g.dataset.nunique(), median_z=g.z.median(),
                     ratio_kstar=g.r_k_star.median(), ratio_kfo=g.r_kfo.median(), ratio_kfo_finite=g.r_kfo[fin].median(), share_kfo_finite=fin.mean(),
                     ratio_gauss=g.r_k_gauss.median(), ratio_gauss_finite=g.r_k_gauss[fin].median(), ratio_laplace=g.r_k_laplace.median(),
                     share_gauss_finite=np.isfinite(g.k_gauss).mean(),
                     median_gauss_over_kstar=g.gauss_over_obs.median(), median_gauss_over_kfo=(g.k_gauss / g.kfo)[fin].median(),
                     share_obs_below_gauss=(g.k_star < g.k_gauss).mean(), median_excess_kurtosis=g.excess_kurtosis.median()))
s = pd.DataFrame(rows)
s.to_csv("results/tables/e10_light_tail.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(s.round(3).to_string())
