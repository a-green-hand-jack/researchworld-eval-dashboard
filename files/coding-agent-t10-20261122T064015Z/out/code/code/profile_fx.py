"""Population (cross-validated) variance explained for Y by f alone vs (f, X) for the census sets. Writes results/profile_fx.csv"""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import cross_val_predict
rows = []
for nm in ["census_income", "census_healthcare", "census_education"]:
    d = np.load(f"/work/data/{nm}.npz"); Y, f, X = d["Y"].astype(float), d["Yhat"], d["X"]
    idx = np.random.default_rng(0).choice(len(Y), 60000, replace=False)
    Y, f, X = Y[idx], f[idx], X[idx]
    r = dict(source=nm, p=X.shape[1], rho2=np.corrcoef(Y, f)[0, 1] ** 2)
    for lab, F in [("f", f[:, None]), ("fX", np.column_stack([f, X])), ("X", X)]:
        p = cross_val_predict(HistGradientBoostingRegressor(max_iter=100, random_state=0), F, Y, cv=5)
        r["R2_" + lab] = 1 - np.mean((Y - p) ** 2) / Y.var()
    rows.append(r)
df = pd.DataFrame(rows); df.to_csv("/work/results/profile_fx.csv", index=False); print(df.round(4).to_string())
