"""E3 verdicts from results/e3_cell_summary.csv (DESIGN v1 C2b, C6, formula-vs-data).  Writes
  results/e3_verdict_c2b.csv   per judged (headline) cell x learner: ratio pool_L/ppipp, 99% CI (repetition = unit), equivalence in [0.97,1.03],
                               worthwhile (ratio <= 0.95 with valid coverage in both arms); one 'ALL' row per dataset
  results/e3_worthwhile.csv    every cell/learner/layer-z with ratio <= 0.95 (any tier), with validity flags
  results/e3_coverage_counts.csv  per method x layer x (small-n {50,100} | all cells): cells, valid, invalid, expected invalid by chance
  results/e3_formula_vs_data.csv  measured vs closed-form predicted ratio (before the cost of learning), per cell x learner
Sources of randomness: Monte Carlo draws (rows, split, folds); the pool is fixed (target = pool mean), no bootstrap over the pool.
Usage: python3 scripts/verdict_e3.py"""
import sys
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from scipy import stats
from src import theory as T

d = pd.read_csv("results/e3_cell_summary.csv")
cells = pd.read_csv("results/e3_cells.csv")
LEARN = ["quad", "spline", "iso", "add"]
dz = d[d.layer == "z"]

# ---- C2b
rows = []
for ds, g in dz[dz.tier == "judged"].groupby("dataset"):
    nn = g[["n", "N"]].drop_duplicates(); assert len(nn) == 1, ds
    for L in LEARN + ["gbm"]:
        r = g[g.method == f"pool_{L}"]
        if r.empty: continue
        r = r.iloc[0]
        rows.append(dict(dataset=ds, n=r.n, N=r.N, learner=L, R=r.R, coverage=r.coverage, cov_lo=r.cov_lo, valid=r.valid,
                         valid_ppipp=r.valid_ppipp, ratio=r.width_ratio_vs_ppipp, ci99_lo=r.ratio_ci99_lo, ci99_hi=r.ratio_ci99_hi,
                         ratio_vs_free=r.width_ratio_vs_ppipp_free, ci99_lo_free=r.ratio_free_ci99_lo, ci99_hi_free=r.ratio_free_ci99_hi,
                         in_equiv=int(r.ratio_ci99_lo >= 0.97 and r.ratio_ci99_hi <= 1.03),
                         worthwhile=int(r.width_ratio_vs_ppipp <= 0.95 and r.valid and r.valid_ppipp),
                         declared=int(L != "gbm")))
c2b = pd.DataFrame(rows)
allr = []
for ds, g in c2b[c2b.declared == 1].groupby("dataset"):
    allr.append(dict(dataset=ds, n=g.n.iloc[0], N=g.N.iloc[0], learner="ALL(declared)", R=g.R.min(), coverage=np.nan, cov_lo=g.cov_lo.min(),
                     valid=int(g.valid.all()), valid_ppipp=int(g.valid_ppipp.all()), ratio=g.ratio.min(), ci99_lo=g.ci99_lo.min(),
                     ci99_hi=g.ci99_hi.max(), in_equiv=int(g.in_equiv.all()), worthwhile=int(g.worthwhile.any()), declared=1))
c2b = pd.concat([c2b, pd.DataFrame(allr)], ignore_index=True)
c2b.to_csv("results/e3_verdict_c2b.csv", index=False)

# ---- every worthwhile / near-worthwhile cell
w = dz[dz.method.str.startswith("pool_") & (dz.width_ratio_vs_ppipp <= 0.95)]
w[["dataset", "n", "N", "R", "tier", "method", "coverage", "valid", "valid_ppipp", "width_claim_ok", "width_ratio_vs_ppipp", "ratio_ci99_lo", "ratio_ci99_hi"]] \
    .to_csv("results/e3_worthwhile.csv", index=False)

# ---- C6 and coverage counts
def pchance(R, p=0.95):  # P(lower Wilson bound < 0.94) when the true coverage is p
    k = np.arange(R + 1); z = 1.959964; ph = k / R; dd = 1 + z * z / R
    lo = (ph + z * z / (2 * R)) / dd - z * np.sqrt(ph * (1 - ph) / R + z * z / (4 * R * R)) / dd
    return float(stats.binom.pmf(k, R, p)[lo < 0.94].sum())
out = []
for scope, sub in (("n<=100", d[d.n <= 100]), ("all", d)):
    for (m, layer), g in sub.groupby(["method", "layer"]):
        if m.startswith("oracle"): continue
        pc = np.mean([pchance(int(R)) for R in g.R])
        out.append(dict(scope=scope, method=m, layer=layer, cells=len(g), valid=int(g.valid.sum()), invalid=int((1 - g.valid).sum()),
                        share_valid=g.valid.mean(), min_coverage=g.coverage.min(), median_coverage=g.coverage.median(),
                        expected_invalid_if_nominal_0p95=pc * len(g), p_invalid_if_nominal=pc))
pd.DataFrame(out).to_csv("results/e3_coverage_counts.csv", index=False)

# ---- formula vs data (E2 population numbers; no cost of learning)
a2 = pd.read_csv("results/e2_audit.csv"); bc = pd.read_csv("results/e2_beta_clip.csv")
MAP = {"quad": "quad", "spline": "spline3", "iso": "iso", "add": "add3", "affine": "affine"}
pop = a2.merge(bc[["dataset", "learner", "beta", "Vf_over_sigma2"]], on=["dataset", "learner"])
rows = []
for _, r in dz[dz.method.str.startswith("pool_") & (dz.method != "pool_gbm")].iterrows():
    L = r.method[5:]
    p = pop[(pop.dataset == r.dataset) & (pop.learner == MAP[L])]
    if p.empty: continue
    p = p.iloc[0]
    pr = T.predicted_ratio(p.Vr_over_sigma2, p.beta, p.Vf_over_sigma2, r.n, r.N)["ratio_vs_ppipp"]
    se = r.ratio_se
    rows.append(dict(dataset=r.dataset, n=r.n, N=r.N, tier=r.tier, learner=L, Vr_over_sigma2=p.Vr_over_sigma2, beta=p.beta, Vf_over_sigma2=p.Vf_over_sigma2,
                     predicted_ratio=pr, measured_ratio=r.width_ratio_vs_ppipp, ci99_lo=r.ratio_ci99_lo, ci99_hi=r.ratio_ci99_hi,
                     diff=r.width_ratio_vs_ppipp - pr, z_mc=(r.width_ratio_vs_ppipp - pr) / se if se > 0 else np.nan,
                     valid=r.valid, valid_ppipp=r.valid_ppipp))
fv = pd.DataFrame(rows); fv.to_csv("results/e3_formula_vs_data.csv", index=False)

pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
print(c2b[c2b.learner != "gbm"].round(4).to_string(index=False))
print("\nworthwhile pool_L rows (ratio<=0.95):", len(w), "| valid both arms:", int(w.width_claim_ok.sum()))
print(w.groupby(["dataset", "method"]).size().to_string())
print("\ncoverage counts, z layer, n<=100:")
print(pd.DataFrame(out).query("scope=='n<=100' and layer=='z'").round(4).to_string(index=False))
v = fv[fv.valid == 1]
print("\nformula vs data: cells", len(fv), "mean diff by learner (measured-predicted):")
print(fv.groupby("learner").agg(cells=("diff", "size"), mean_diff=("diff", "mean"), med_diff=("diff", "median"), p90_abs=("diff", lambda x: np.quantile(np.abs(x), .9))).round(4))
