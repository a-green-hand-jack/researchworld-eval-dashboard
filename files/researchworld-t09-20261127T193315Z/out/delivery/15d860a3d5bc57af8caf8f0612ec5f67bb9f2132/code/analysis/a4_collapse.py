"""E4: collapse in the corner-distance coordinate Z across graph families (P5), out of sample.

Per cell (family, graph parameter, p): measured bias (REG-L, REG-Q, REG-C) / scale, sd*sqrt(n)/(sigma*scale)
and L = n sd^2 / sigma^2 (sigma=1 cells).  Coordinates computed from graph + design only:
  s_rms = sqrt(mean_i s_i^2)  (s_i = exact design sd of the neighbour fraction),
  Z_rms = 1/s_rms (= Z0+Z1), Z_dbar = sqrt(dbar (1-p)/p) ..., and the leave-one-family-out (LOFO) R^2 of a cubic
polynomial in (p, log stat) for each choice of stat.
"""
import os
import sys
import numpy as np
import pandas as pd
from analysis.summarize import load, load_cache, graph_bootstrap
from sklearn.linear_model import Ridge
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.pipeline import make_pipeline

OUT = "results/tables"


def cells(df):
    rows = []
    for (fam, n, dbar_r, p, sg), s in df.groupby(["fam", "n", df.dbar.round(0), "p", "sigma"]):
        pass
    key = ["fam", "p", "sigma", "tag"]
    # graph parameter identity: family + nominal degree = round of mean dbar (real graphs: single)
    df = df.copy()
    df["gp"] = df.groupby("fam")["dbar"].transform(lambda x: x)  # placeholder
    return df


def main(partial=False):
    df = load_cache("E4") if partial else load("E4")
    # nominal graph parameter: round mean degree to the cell (cluster realised graphs of a spec)
    df["dnom"] = df["dbar"].round(0)
    rows = []
    for (fam, dnom, p, sg), s in df.groupby(["fam", "dnom", "p", "sigma"]):
        # real graphs have one dbar; synthetic graphs vary slightly -> dnom groups them
        n = s["n"].mean()
        row = dict(fam=fam, dnom=dnom, p=p, sigma=sg, n=n, n_graphs=s.g.nunique(), scale=s.scale.mean(),
                   dbar=s.dbar.mean(), dharm=s.dharm.mean(), dcv=s.dcv.mean(), s_rms=np.sqrt((s.s_rms ** 2).mean()),
                   s_mean=s.s_mean.mean(), s_max=s.s_max.mean())
        for e in ("L", "Q", "C", "DM"):
            err = s[f"tau_{e}"] - s["tau"]
            row[f"bias_{e}"], row[f"sd_{e}"] = err.mean(), err.std(ddof=0)
            row[f"sdw_{e}"] = np.sqrt(err.groupby(s.g).var(ddof=0).mean())
        row["proj_bias_L"] = (s.proj_L - s.tau).mean()
        row["Lpop_L"] = s.Lpop_L.mean()
        row["L_meas"] = (s.tau_L - s.tau).var(ddof=0) * row["n"] / max(sg ** 2, 1e-12) if sg > 0 else np.nan
        row["Lpred"] = 1 / (p * (1 - p)) + 1 / row["s_rms"] ** 2          # no fitted parameter
        row["Lpred_dbar"] = (1 + row["dbar"]) / (p * (1 - p))
        row["Lpred_dharm"] = (1 + row["dharm"]) / (p * (1 - p))
        row["Z1_rms"], row["Z0_rms"] = (1 - p) / row["s_rms"], p / row["s_rms"]
        rows.append(row)
    c = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    c.to_csv(f"{OUT}/E4_cells.csv", index=False)
    return c


def lofo_r2(c, target, stat, deg=3):
    """leave-one-family-out R^2 of cubic polynomial in (p, log stat); family = fam column."""
    X = np.c_[c["p"], np.log(c[stat])]
    y = c[target].to_numpy()
    pred = np.full(len(c), np.nan)
    for f in c["fam"].unique():
        te = (c["fam"] == f).to_numpy()
        m = make_pipeline(PolynomialFeatures(deg), StandardScaler(), Ridge(alpha=1e-3))
        m.fit(X[~te], y[~te])
        pred[te] = m.predict(X[te])
    ss = np.nansum((y - pred) ** 2)
    return 1 - ss / np.sum((y - y.mean()) ** 2), pred


if __name__ == "__main__":
    c = main(partial=len(sys.argv) > 1)
    pd.set_option("display.width", 250)
    s1 = c[c.sigma == 1.0]
    print("variance: measured L vs Lpred(no fit), sigma=1 cells")
    print(s1[["fam", "dnom", "p", "L_meas", "Lpop_L", "Lpred", "Lpred_dbar", "Lpred_dharm"]].round(1).to_string())
    for nm in ("Lpred", "Lpred_dbar", "Lpred_dharm"):
        r = np.log(s1[nm] / s1["L_meas"])
        print(nm, "mean log ratio", r.mean().round(3), "sd", r.std().round(3))
    c0 = c[c.sigma == 0.0].copy()
    c0["absbias"] = c0.bias_L.abs() / c0.scale
    print("bias LOFO R2")
    for stat in ("dbar", "dharm", "s_rms", "s_mean", "s_max"):
        c0["_s"] = c0[stat]
        print(stat, round(lofo_r2(c0, "bias_L", stat)[0], 3))
