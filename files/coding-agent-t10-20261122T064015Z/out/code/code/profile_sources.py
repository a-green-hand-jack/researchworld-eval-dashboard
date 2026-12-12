"""Population-level profile of every source: theta, Var(Y), rho^2 (squared corr of Y and f), eta^2 (correlation
ratio of the monotone calibration), #distinct f, and the predicted asymptotic width ratio (calibrated / PPI++)
r*(w) = sqrt((1 - w eta^2)/(1 - w rho^2)) at w = N/(N+n) for a few n and N=5000.  Writes results/profile.csv"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
import sources as S
names = (S.PPI_SETS + ["plankton", "ballots"] + S.DERIVED +
         ["galaxies@oc3", "galaxies@uc3", "alphafold@oc3", "census_healthcare@oc3", "forest@oc3",
          "gene_expression@exp", "census_education@exp", "census_income@exp"] +
         [f"synB_b{b}" for b in (1, 2, 0.5, 0.25)] + [f"synG_c{c}" for c in (0, 0.5, 1, 2)])
rows = []
for nm in names:
    s = S.make_source(nm)
    r = dict(source=nm, P=getattr(s, "P", np.nan), theta=s.theta, var_y=s.var_y, rho2=s.rho2, eta2=s.eta2,
             n_distinct_f=len(np.unique(s.f)) if hasattr(s, "f") else np.nan)
    if hasattr(s, "f"):   # 5-fold cross-fitted isotonic fit: 1 - MSE_cv / Var(Y); guards against in-sample overfit of eta2
        from sklearn.isotonic import IsotonicRegression
        fold = np.random.default_rng(0).integers(0, 5, len(s.f)); pred = np.empty(len(s.f))
        for k in range(5):
            ir = IsotonicRegression(increasing="auto", out_of_bounds="clip").fit(s.f[fold != k], s.Y[fold != k])
            pred[fold == k] = ir.predict(s.f[fold == k])
        r["eta2_cv"] = 1 - np.mean((s.Y - pred) ** 2) / s.var_y
    for n in (100, 500, 2000):
        w = 5000 / (5000 + n)
        r[f"rstar_n{n}"] = np.sqrt((1 - w * s.eta2) / (1 - w * s.rho2))
    rows.append(r)
df = pd.DataFrame(rows); df["eta2_minus_rho2"] = df.eta2 - df.rho2
df.to_csv("/work/results/profile.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(df.round(4).to_string(index=False))
