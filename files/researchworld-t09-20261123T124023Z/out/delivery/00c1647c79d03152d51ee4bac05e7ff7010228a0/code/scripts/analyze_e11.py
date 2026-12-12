"""Evaluation of the PREREG.md addendum (grid e11): D4 degree transport vs D1/D3/leverage, and post-selection estimators.
python3 scripts/analyze_e11.py -> results/summary/e11_rank.csv, e11_est.csv, e11_sel.csv"""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

raw = pd.read_parquet("results/raw/e11.parquet")
raw["graph"] = raw["graph.kind"]
raw["mech"] = raw["tag"]
raw["p"] = raw["design.p"]
CELL = ["graph", "mech", "p"]
SCALE = 2.0
HET = {"ba", "egofb", "stanford3"}
SHARE = {"linear", "convex", "threshold", "het-direct"}
raw["cls"] = np.where(~raw.graph.isin(HET), "homogeneous (ER)", np.where(raw.mech.isin(SHARE), "heterogeneous x shared h", "heterogeneous x violating"))
raw["lev"] = raw["sd_y"] * np.sqrt(raw["REG-L_L"] / raw["n_eff"])
raw["err_L"] = raw["REG-L"] - raw["tau"]
g = raw.groupby(CELL + ["cls"], as_index=False)
cells = g.agg(bias=("err_L", "mean"), bias_sd=("err_L", "std"), n=("err_L", "size"), D4=("d4", "median"), D4_cover=("d4", lambda x: x.notna().mean()),
              D1=("d1", "median"), D3=("d3_B", "median"), lev=("lev", "median"), bias_pred=("REG-L_biaspred", "mean"))
cells["abs_bias"] = cells.bias.abs()
cells["bias_se"] = cells.bias_sd / np.sqrt(cells.n)
cells["positive"] = cells.abs_bias > 0.10 * SCALE
cells.to_csv("results/summary/e11_cells.csv", index=False)

rng = np.random.default_rng(0)


def rho_ci(x, y, B=2000):
    ok = x.notna() & y.notna()
    x, y = x[ok].to_numpy(), y[ok].to_numpy()
    if len(x) < 6:
        return np.nan, np.nan, np.nan, len(x)
    r = spearmanr(x, y)[0]
    bs = [spearmanr(x[i], y[i])[0] for i in (rng.integers(0, len(x), len(x)) for _ in range(B))]
    bs = np.array([b for b in bs if b == b])
    return r, np.quantile(bs, 0.025), np.quantile(bs, 0.975), len(x)


rows = []
for cls, d in cells.groupby("cls"):
    for sc in ("D4", "D1", "D3", "lev"):
        r, lo, hi, n = rho_ci(d[sc], d.abs_bias)
        rows.append(dict(cls=cls, score=sc, spearman=r, lo=lo, hi=hi, n_cells=n))
        # also against the signed-bias magnitude conditional on resolved bias
pd.DataFrame(rows).to_csv("results/summary/e11_rank.csv", index=False)
print(pd.DataFrame(rows).round(3).to_string())

# estimators on the same draws: bias, sd, rmse (normalised) with CIs, per cell; and aggregate ratios to REG-L
ESTS = ["DM", "REG-L", "REG-Q", "REG-G", "REG-O", "REG-AIC", "REG-BIC", "REG-AIC-split", "REG-BIC-split", "REG-LASSO", "REG-D4"]
out = []
for key, d in raw.groupby(CELL + ["cls"]):
    for e in ESTS:
        if e not in d or d[e].isna().all():
            continue
        err = (d[e] - d["tau"]).to_numpy(); ok = ~np.isnan(err); err = err[ok]
        idx = rng.integers(0, len(err), (300, len(err)))
        rm = np.sqrt((err[idx] ** 2).mean(1))
        out.append(dict(zip(CELL + ["cls"], key), est=e, n=len(err), bias=err.mean(), bias_se=err.std(ddof=1) / np.sqrt(len(err)), sd=err.std(ddof=1),
                        rmse=float(np.sqrt((err ** 2).mean())), rmse_lo=np.quantile(rm, .025), rmse_hi=np.quantile(rm, .975),
                        rmse_norm=float(np.sqrt((err ** 2).mean())) / SCALE))
E = pd.DataFrame(out)
E.to_csv("results/summary/e11_est.csv", index=False)
piv = E.pivot_table(index=CELL + ["cls"], columns="est", values="rmse_norm")
ratio = piv.div(piv["REG-L"], axis=0)
agg = ratio.groupby("cls").median().T
print(agg.round(2).to_string())
wins = (ratio < 1).groupby("cls").mean().T
agg.join(wins, rsuffix="_win").to_csv("results/summary/e11_sel.csv")
print(wins.round(2).to_string())
# which terms the selection rules keep
for c in ("REG-AIC_sel", "REG-BIC_sel"):
    names = ["g2", "g3", "zg", "zg2", "h2", "ld"]
    s = raw[c].dropna().astype(str)
    print(c, {n: round(float(np.mean([x[i] == "1" for x in s])), 2) for i, n in enumerate(names)})
