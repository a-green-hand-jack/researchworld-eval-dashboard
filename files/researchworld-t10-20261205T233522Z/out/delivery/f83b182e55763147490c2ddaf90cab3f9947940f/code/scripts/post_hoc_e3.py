"""Post hoc (labeled so) E3 additions requested in experiment-repo#7 item 3.
(a) gene_expression (n=300, N=9000): the cell with the smallest pool_L / shipped-PPI++ width ratio among the cells valid in both arms.  It is a
    'descriptive'-tier cell: the judged cell of each dataset is fixed by DESIGN v1 (the headline cell, gene_expression (1000, 10000)); this cell was
    picked by looking at the outcome (the smallest ratio of the 14 gene_expression cells), so it cannot be promoted to the pre-registered tier.
    Written to results/e3_post_hoc_largest_gain.csv: the ten smallest pool_L/ppipp ratios (valid in both arms, z layer, learners quad/spline/iso/add)
    in the whole grid with the family size K, the Bonferroni-adjusted 99% interval (level 1 - 0.01/K, normal on the per-repetition ratio mean, the
    repetition is the unit), and for the same cells the paired ratios against unclipped PPI++ and against the affine control `pool_affine` (the same
    estimator family with the line instead of the spline: it separates 'clip fix / pooling' from 'recalibration beyond a line').
(b) results/e3_coverage_split.csv: the n<=100 validity counts of e3_coverage_counts.csv split by the type of Y (binary: galaxies, forest, alphafold,
    census_healthcare; continuous: gene_expression, census_income; census_education has 24 ordered levels and is counted as continuous), with
    classical, ppi, ppipp, ppipp_free, pool_affine/spline side by side; and results/e3_coverage_pairs.csv: per method pair, the number of cells in
    which the first is invalid and the second valid (z layer, n<=100): it shows how much of the PPI++ failure is shared with labeled-only.
Usage: python3 -I scripts/post_hoc_e3.py"""
import glob, os
import numpy as np, pandas as pd
from scipy import stats

d = pd.read_csv("results/e3_cell_summary.csv"); dz = d[d.layer == "z"]
# ---- (a)
L = ["pool_quad", "pool_spline", "pool_iso", "pool_add"]
c = dz[dz.method.isin(L) & (dz.valid == 1) & (dz.valid_ppipp == 1) & (dz.R >= 10000)].copy()
K = len(c); alpha = 0.01 / K; zc = stats.norm.ppf(1 - alpha / 2)
c = c.sort_values("width_ratio_vs_ppipp").head(10).copy()
rows = []
for r in c.itertuples():
    fn = [f for f in glob.glob(f"results/raw/e3/{r.dataset}_{r.n}_{r.N}_*.npz") if not f.endswith("_strat.npz") and not f.endswith("_gbm.npz")]
    assert len(fn) == 1, fn
    z = np.load(fn[0]); nm = list(z["names"]); w = z["hi_z"] - z["lo_z"]; ip = nm.index("ppipp")
    ok = w[:, ip] > 0
    def paired(a, b):
        x = w[ok, nm.index(a)] / w[ok, nm.index(b)]; m, s = x.mean(), x.std(ddof=1) / np.sqrt(len(x)); return m, s
    m, s = paired(r.method, "ppipp"); mf, sf = paired(r.method, "ppipp_free"); ma, sa = paired(r.method, "pool_affine")
    rows.append(dict(dataset=r.dataset, n=r.n, N=r.N, R=r.R, tier=r.tier, learner=r.method[5:], coverage=r.coverage, cov_lo=r.cov_lo, ratio_vs_ppipp=m,
                     ci99_lo=m - 2.5758 * s, ci99_hi=m + 2.5758 * s, family_K=K, bonf_level=1 - alpha, bonf_lo=m - zc * s, bonf_hi=m + zc * s,
                     ratio_vs_ppipp_free=mf, free_lo=mf - 2.5758 * sf, free_hi=mf + 2.5758 * sf,
                     ratio_vs_pool_affine=ma, affine_lo=ma - 2.5758 * sa, affine_hi=ma + 2.5758 * sa))
pd.DataFrame(rows).to_csv("results/e3_post_hoc_largest_gain.csv", index=False)
print(pd.DataFrame(rows).round(4).to_string())
# ---- (b)
ybin = {"galaxies": "binary", "forest": "binary", "alphafold": "binary", "census_healthcare": "binary", "gene_expression": "continuous",
        "census_income": "continuous", "census_education": "continuous"}
e2 = pd.read_csv("results/e2_audit.csv").drop_duplicates("dataset").set_index("dataset")
for k, v in ybin.items(): assert (e2.loc[k, "Y_binary"] == (v == "binary")) or k == "census_education", k
s = d[(d.n <= 100) & (d.layer == "z") & d.dataset.isin(ybin)].copy(); s["y_type"] = s.dataset.map(ybin)
out = []
for (yt, m), g in s.groupby(["y_type", "method"]):
    if m.startswith("oracle"): continue
    out.append(dict(y_type=yt, method=m, layer="z", cells=len(g), valid=int(g.valid.sum()), share_valid=g.valid.mean(), median_coverage=g.coverage.median(), min_coverage=g.coverage.min()))
pd.DataFrame(out).to_csv("results/e3_coverage_split.csv", index=False)
t = pd.DataFrame(out); print(t[t.method.isin(["classical", "ppi", "ppipp", "ppipp_free", "pool_affine", "pool_spline", "stratppi"])].round(3).to_string())
wide = s.pivot_table(index=["dataset", "n", "N"], columns="method", values="valid")
pairs = []
for a, b in (("ppipp", "classical"), ("ppipp", "ppi"), ("ppi", "ppipp"), ("classical", "ppipp"), ("pool_spline", "classical"), ("ppipp", "pool_spline"), ("pool_spline", "ppipp")):
    for yt in ("binary", "continuous", "all"):
        w = wide if yt == "all" else wide[[ybin[i[0]] == yt for i in wide.index]]
        pairs.append(dict(y_type=yt, first_invalid=a, second_valid=b, cells=len(w), n_first_invalid=int((w[a] == 0).sum()), n_first_invalid_second_valid=int(((w[a] == 0) & (w[b] == 1)).sum()),
                          n_both_invalid=int(((w[a] == 0) & (w[b] == 0)).sum())))
pd.DataFrame(pairs).to_csv("results/e3_coverage_pairs.csv", index=False); print(pd.DataFrame(pairs).to_string())
