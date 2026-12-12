"""Load suite results and summarise (bias, SD, RMSE with Monte Carlo errors; predictions vs measurements)."""
from __future__ import annotations
import glob, os
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "results")
EST_COLS = ["DM", "L", "Lc", "Q", "C3", "G", "O", "HT0", "HJ0", "HT25", "HJ25", "HT10", "HJ10", "GBM", "RF", "GCN1", "GCN2", "SEL_aic", "SEL_bic", "SEL_lasso", "SEL_aic_split", "SEL_bic_split", "SEL_lasso_split", "TAN", "TANs"]


def load(suite):
    """Load a suite's reps/graph/theory/cfg tables. "a+b" pools suite b into suite a (a top-up with fresh graph draws, same cell tags):
    b's cell ids take a's prefix and its graph-draw index `gi` is shifted past a's, so every (cell, gi) is unique and the cell metrics
    average over all draws; cfg keeps a's row with ngraphs summed."""
    if "+" in suite:
        first, *rest = suite.split("+")
        out = list(load(first))
        for b in rest:
            nb = list(load(b))
            shift = int(out[0]["gi"].max()) + 1
            for k in range(4):
                t = nb[k].copy()
                if len(t):
                    t["cell"] = t["cell"].str.replace(b + ".", first + ".", n=1, regex=False)
                    if "gi" in t:
                        t["gi"] = t["gi"] + shift
                nb[k] = t
            for k in range(3):
                out[k] = pd.concat([out[k], nb[k]], ignore_index=True)
            both = set(out[0]["cell"].unique()) & set(nb[0]["cell"].unique())
            cfg = out[3][out[3]["cell"].isin(both)].copy()
            cfg["ngraphs"] = (cfg["ngraphs"].astype(int) + nb[3].groupby("cell")["ngraphs"].first().astype(int).reindex(cfg["cell"]).to_numpy())
            for k in (0, 1, 2):
                out[k] = out[k][out[k]["cell"].isin(both)]
            out[3] = cfg
        return tuple(out)
    d = os.path.join(ROOT, suite)
    def cat(ext):
        fs = sorted(glob.glob(os.path.join(d, f"*.{ext}.parquet")))
        return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()
    reps = cat("reps")
    done = set(reps["cell"].unique()) if len(reps) else set()
    cfg = cat("cfg"); cfg = cfg[cfg["cell"].isin(done)]
    gr = cat("graph"); th = cat("theory")
    return reps, gr, th, cfg


def est_metrics(reps, S=2.0):
    """Per (cell, gi, estimator): bias, sd, rmse, their MC SEs, sign-error rate, undefined rate, mean leverage."""
    rows = []
    for (cell, gi), g in reps.groupby(["cell", "gi"]):
        tau = g["tau"].iloc[0]
        for e in EST_COLS:
            if e not in g:
                continue
            v = g[e].to_numpy(float)
            ok = np.isfinite(v)
            R = int(ok.sum())
            if R < 5:
                rows.append(dict(cell=cell, gi=gi, est=e, R=R, undefined=1 - R / len(v)))
                continue
            x = v[ok] - tau
            b = x.mean(); sd = x.std(ddof=1)
            mse = (x ** 2).mean()
            se_mse = (x ** 2).std(ddof=1) / np.sqrt(R)
            rmse = np.sqrt(mse)
            lev = g[f"lev_{e}"].median() if f"lev_{e}" in g else np.nan
            rows.append(dict(cell=cell, gi=gi, est=e, R=R, undefined=1 - R / len(v), tau=tau, bias=b, bias_se=sd / np.sqrt(R),
                             sd=sd, rmse=rmse, rmse_se=se_mse / (2 * rmse + 1e-12), nrmse=rmse / S,
                             sign_err=float(np.mean(np.sign(v[ok]) != np.sign(tau))), lev_med=lev,
                             lev_mean=g[f"lev_{e}"].mean() if f"lev_{e}" in g else np.nan))
    return pd.DataFrame(rows)


def cell_table(reps, gr, th, cfg, S=2.0):
    """Cell-level table: estimator metrics averaged over graph draws (with across-graph SD) joined with config + theory."""
    m = est_metrics(reps, S)
    agg = m.groupby(["cell", "est"]).agg(R=("R", "sum"), ng=("gi", "nunique"), bias=("bias", "mean"),
                                          bias_gsd=("bias", "std"), bias_se=("bias_se", lambda x: np.sqrt((x ** 2).mean() / len(x))),
                                          sd=("sd", "mean"), rmse=("rmse", "mean"), rmse_gsd=("rmse", "std"),
                                          nrmse=("nrmse", "mean"), sign_err=("sign_err", "mean"),
                                          undefined=("undefined", "mean"), lev=("lev_med", "mean")).reset_index()
    return agg
