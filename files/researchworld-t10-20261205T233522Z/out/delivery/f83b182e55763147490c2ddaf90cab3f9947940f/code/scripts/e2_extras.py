"""E2 companion file results/e2_beta_clip.csv: per (dataset, learner) of results/e2_audit.csv, the slope beta = Cov(Y,f)/Var(f)
(population OLS slope of Y on f over the full pool; equals the beta of the best-in-class g because Cov(g,f)=Cov(Y,f) for any
projection-closed class), V_f/sigma^2 with sigma^2 = mse_learner (the MSE used for V_r/sigma^2 in e2_audit.csv), and the closed-form
clip part of the shipped PPI++ at the headline (n, N) of the dataset (DESIGN s2; from src/theory.variances):
  clip_part_headline = n * (Var_ppipp_clipped - Var_ppipp_free) / sigma^2   (units sigma^2/n; 0 when lambda* in [0,1])
  Vr_part_headline   = n * (Var_ppipp_free - Var_eff) / sigma^2             (miscalibration part, units sigma^2/n)
Population quantities only (no cost of learning, no sampling); no randomness.
Usage: python3 scripts/e2_extras.py DATA_DIR"""
import sys
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from src import realsim as S, theory as T

HEAD = {"forest": (100, 300), "alphafold": (1000, 1000), "galaxies": (1000, 3000), "gene_expression": (1000, 10000),
        "census_income": (1000, 30000), "census_healthcare": (1000, 30000), "census_education": (1000, 30000)}
ddir = sys.argv[1]
a = pd.read_csv("results/e2_audit.csv")
rows = []
for ds, g in a.groupby("dataset", sort=False):
    Y, Z = S.load_pool(ds, ddir); f = Z[:, 0]
    Y = Y.astype(float); f = f.astype(float)
    Vf = f.var(); beta = np.cov(Y, f, bias=True)[0, 1] / Vf
    n, N = HEAD.get(ds, (np.nan, np.nan))
    for _, r in g.iterrows():
        s2 = r.mse_learner; ar = max(r.Vr_over_sigma2, 0.0)
        row = dict(dataset=ds, learner=r.learner, beta=beta, Vf=Vf, Vf_over_sigma2=Vf / s2, Vr_over_sigma2=r.Vr_over_sigma2, n=n, N=N)
        if not np.isnan(n):
            v = T.variances(ar, None, beta, Vf / s2, n, N)
            row.update(clip_part_headline=n * (v["ppipp"] - v["ppipp_free"]), Vr_part_headline=n * (v["ppipp_free"] - v["eff"]),
                       lambda_star_headline=beta * N / (n + N), clip_binds=int(beta * N / (n + N) > 1))
        rows.append(row)
pd.DataFrame(rows).to_csv("results/e2_beta_clip.csv", index=False)
print(pd.DataFrame(rows).groupby("dataset").first().round(4).to_string())
