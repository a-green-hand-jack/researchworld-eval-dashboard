"""E4 step 1: build the constructed fixed predictors (before any interval run) and record their predicted
V_r/sigma^2 (full pool, out-of-fold, learners fixed in DESIGN v2).

Pools / sources (source rows are never in the pool):
  wine_in      : white wine, random half = source, other half = pool            (predictor trained on the same population)
  wine_shift   : red wine = source, all white wine = pool                        (population shift)
  cal_in       : California Housing, random half = source, other half = pool
  cal_shift    : source = block groups with latitude >= median (north), pool = south
  acs_in       : ACS 2019 CA person records (ACSIncome-style filter), random 30% = source (<=60000 rows), rest = pool
  acs_shift    : source = same CA sample (<=60000 rows), pool = ACS 2019 TX
Predictors per pool: gbm = HistGradientBoostingRegressor(max_iter=200, lr=0.1, random_state=0) [flexible],
lin = LinearRegression [mismatched class].  Distortions (monotone) of the raw prediction f0, z=(f0-mean)/sd:
  id, affine (z*2.5+1.7), exp (exp(0.5 z)), tanh (tanh z), cube (z^3).
Output: data/e4/pools/<pool>__<pred>__<distortion>.npz (Y, f, X), results/e4_predictors.csv.
Usage: python3 -I scripts/e4_build.py
"""
import sys, io, zipfile, csv
import numpy as np
import pandas as pd
sys.path.insert(0, ".")
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.datasets import fetch_california_housing
from src import realsim as S, theory as T

D = "data/e4/"
FEATS = ["AGEP", "COW", "SCHL", "MAR", "OCCP", "POBP", "RELSHIPP", "WKHP", "SEX", "RAC1P"]


def acs(state):
    from folktables import ACSDataSource
    d = ACSDataSource(survey_year="2019", horizon="1-Year", survey="person", root_dir=D).get_data(states=[state], download=True)
    d = d[(d.AGEP > 16) & (d.PINCP > 100) & (d.WKHP > 0) & (d.PWGTP >= 1)]
    return d[FEATS].to_numpy(float), d.PINCP.to_numpy(float) / 1000.0


def sources():
    rng = np.random.default_rng(0)
    z = zipfile.ZipFile(D + "wine.zip")
    red = pd.read_csv(io.BytesIO(z.read("winequality-red.csv")), sep=";")
    white = pd.read_csv(io.BytesIO(z.read("winequality-white.csv")), sep=";")
    Xr, yr = red.drop(columns="quality").to_numpy(float), red.quality.to_numpy(float)
    Xw, yw = white.drop(columns="quality").to_numpy(float), white.quality.to_numpy(float)
    h = rng.permutation(len(yw)); a, b = h[: len(h) // 2], h[len(h) // 2:]
    out = {"wine_in": ((Xw[a], yw[a]), (Xw[b], yw[b])), "wine_shift": ((Xr, yr), (Xw, yw))}
    ch = fetch_california_housing(data_home=D); Xc, yc = ch.data, ch.target
    h = rng.permutation(len(yc)); a, b = h[: len(h) // 2], h[len(h) // 2:]
    out["cal_in"] = ((Xc[a], yc[a]), (Xc[b], yc[b]))
    lat = Xc[:, 6]; north = lat >= np.median(lat)
    out["cal_shift"] = ((Xc[north], yc[north]), (Xc[~north], yc[~north]))
    Xa, ya = acs("CA"); h = rng.permutation(len(ya)); k = min(60000, int(0.3 * len(ya)))
    src = h[:k]; rest = h[k:]
    out["acs_in"] = ((Xa[src], ya[src]), (Xa[rest], ya[rest]))
    Xt, yt = acs("TX")
    out["acs_shift"] = ((Xa[src], ya[src]), (Xt, yt))
    return out


def distort(f0, name):
    z = (f0 - f0.mean()) / f0.std()
    return {"id": f0, "affine": 2.5 * z + 1.7, "exp": np.exp(0.5 * z), "tanh": np.tanh(z), "cube": z**3}[name]


def main():
    import os
    os.makedirs(D + "pools", exist_ok=True)
    rows = []
    for pool, ((Xs, ys), (Xp, yp)) in sources().items():
        for pred, mk in (("gbm", lambda: HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, random_state=0)),
                         ("lin", LinearRegression)):
            f0 = mk().fit(Xs, ys).predict(Xp)
            for dist in ("id", "affine", "exp", "tanh", "cube"):
                f = distort(f0, dist)
                name = f"{pool}__{pred}__{dist}"
                np.savez_compressed(D + f"pools/{name}.npz", Y=yp, f=f, X=Xp)
                Z = np.column_stack([f, Xp])
                r = T.pool_numbers(yp, Z)
                rows.append(dict(name=name, pool=pool, predictor=pred, distortion=dist, M=len(yp), corr_Yf=np.corrcoef(yp, f)[0, 1], **r))
                print(name, {k: round(v, 4) for k, v in r.items() if isinstance(v, float)}, flush=True)
    with open("results/e4_predictors.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
