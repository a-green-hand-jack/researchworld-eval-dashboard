"""Coverage-scaled A*/CalPPI width ratio from results/astar_valid.csv (experiment-repo#11; idea-review 9).

The raw ratio mean_width(A*)/mean_width(CalPPI) is not like-for-like when the two intervals cover
differently: a normal-theory half-width scales with z = Phi^-1((1+c)/2).  This rescales each cell's
ratio by z(CalPPI coverage)/z(A* coverage), i.e. compares the implied standard errors.  It is an
approximation (normal quantiles, the t correction ignored) and is noisy per cell: the Monte-Carlo se of
a coverage near 0.95 is ~0.01 (600 reps ~0.009), which moves z by ~4%.  The se column propagates that
and the bootstrap interval of the raw ratio; the group rows combine cells assuming independence.
Writes results/astar_valid_adjusted.csv.
"""
import numpy as np, pandas as pd
from scipy.stats import norm

d = pd.read_csv("results/astar_valid.csv")
d = d[d.variant.isin(["plugin_z", "plugin_t", "jack_z", "jack_t"])].copy()
z = lambda c: norm.ppf((1 + c) / 2)
rep = d.reps.to_numpy(float)
se_c = lambda c: np.sqrt(c * (1 - c) / rep)
dz = lambda c: 1 / (2 * norm.pdf(z(c)))            # dz/dc
d["z_ratio"] = z(d.calppi_coverage) / z(d.coverage)
d["ratio_adj"] = d.width_ratio_vs_calppi * d.z_ratio
se_raw = (d.ratio_hi - d.ratio_lo) / 3.92
# the raw ratio's bootstrap se is on the same draws as the coverages; treat the three errors as independent (conservative)
rel = np.sqrt((se_raw / d.width_ratio_vs_calppi) ** 2
              + (se_c(d.calppi_coverage) * dz(d.calppi_coverage) / z(d.calppi_coverage)) ** 2
              + (se_c(d.coverage) * dz(d.coverage) / z(d.coverage)) ** 2)
d["ratio_adj_se"] = d.ratio_adj * rel
cell = d[["dataset", "estimand", "q", "n", "N", "variant", "reps", "coverage", "calppi_coverage",
          "width_ratio_vs_calppi", "z_ratio", "ratio_adj", "ratio_adj_se"]].copy()
cell["level"] = "cell"
g = []
for (est, n, v), s in d.groupby(["estimand", "n", "variant"]):
    g.append(dict(dataset="(mean over cells)", estimand=est, q=np.nan, n=n, N=np.nan, variant=v, reps=int(s.reps.sum()),
                  coverage=s.coverage.mean(), calppi_coverage=s.calppi_coverage.mean(),
                  width_ratio_vs_calppi=s.width_ratio_vs_calppi.mean(), z_ratio=s.z_ratio.mean(),
                  ratio_adj=s.ratio_adj.mean(), ratio_adj_se=np.sqrt((s.ratio_adj_se ** 2).sum()) / len(s),
                  level=f"group of {len(s)} cells"))
out = pd.concat([cell, pd.DataFrame(g)], ignore_index=True)
out.to_csv("results/astar_valid_adjusted.csv", index=False)
pd.set_option("display.width", 200)
print(out[out.level != "cell"].drop(columns=["dataset", "q", "N"]).round(3).to_string())
