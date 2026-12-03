"""Build (Y, Yhat) populations for three extra settings in which WE train the fixed predictor on data disjoint from
the population it is applied to (so the predictor is 'pretrained and frozen' w.r.t. the analysis sample).
  housing_bal : California Housing, Y = 1{MedHouseVal >= 75th pct}; logistic regression with class_weight='balanced'
                trained on a 30% source split (seed 0); population = other 70%.  Scores are deliberately the raw
                'balanced' probabilities (a common, uncalibrated practice).
  housing_reg : California Housing, Y = MedHouseVal; HistGradientBoostingRegressor trained on source-split rows with
                Latitude < 35 only (southern CA); population = other 70% (all of CA).
  wine_xfer   : Y = quality of white wine (4898); HistGradientBoostingRegressor trained on red wine (1599).
Output: data/derived/<name>.npz with Y, Yhat.
"""
import numpy as np, pandas as pd, os, sys
from sklearn.datasets import fetch_california_housing
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
out = "/work/data/derived"; os.makedirs(out, exist_ok=True)
ch = fetch_california_housing(data_home="/work/data/extra/sk", download_if_missing=False)
X, y = ch.data, ch.target
rng = np.random.default_rng(0)
perm = rng.permutation(len(y)); ns = int(0.3 * len(y))
src, pop = perm[:ns], perm[ns:]
thr = np.quantile(y, 0.75)
clf = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000)).fit(X[src], (y[src] >= thr).astype(int))
np.savez(f"{out}/housing_bal.npz", Y=(y[pop] >= thr).astype(float), Yhat=clf.predict_proba(X[pop])[:, 1])
lat = X[:, 6]
s2 = src[lat[src] < 35]
reg = HistGradientBoostingRegressor(max_iter=200, random_state=0).fit(X[s2], y[s2])
np.savez(f"{out}/housing_reg.npz", Y=y[pop], Yhat=reg.predict(X[pop]))
red = pd.read_csv("/work/data/wine/winequality-red.csv", sep=";")
wh = pd.read_csv("/work/data/wine/winequality-white.csv", sep=";")
feats = [c for c in red.columns if c != "quality"]
wr = HistGradientBoostingRegressor(max_iter=200, random_state=0).fit(red[feats].values, red["quality"].values)
np.savez(f"{out}/wine_xfer.npz", Y=wh["quality"].values.astype(float), Yhat=wr.predict(wh[feats].values))
for n in ["housing_bal", "housing_reg", "wine_xfer"]:
    d = np.load(f"{out}/{n}.npz"); print(n, len(d["Y"]), "mean Y %.4f mean f %.4f" % (d["Y"].mean(), d["Yhat"].mean()))
