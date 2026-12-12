"""Cell-level summaries with graph-bootstrap Monte-Carlo CIs.

Replicates are nested (assignments within realised graph); CIs resample graphs.
"""
from __future__ import annotations

import glob
import os

import numpy as np
import pandas as pd

RES = os.environ.get("NETSIM_RESULTS", "/hutian/results")


def load(grid: str) -> pd.DataFrame:
    parts = sorted(glob.glob(os.path.join(RES, f"{grid}.part*of*.parquet")))
    return pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)


def err_summary(df: pd.DataFrame, est: str, group: list[str], B: int = 400, seed: int = 0,
                tau_col="tau", col=None) -> pd.DataFrame:
    """bias, sd, rmse (absolute and /scale), coverage-free; with graph-bootstrap 95% CIs.
    `col` is the estimate column (default tau_<est>)."""
    col = col or f"tau_{est}"
    rng = np.random.default_rng(seed)
    d = df.copy()
    d["_e"] = d[col] - d[tau_col]
    d["_ok"] = d["_e"].notna()
    d["_e"] = d["_e"].fillna(0.0)
    rows = []
    for key, sub in d.groupby(group, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        agg = sub.groupby("g").agg(n=("_ok", "sum"), s1=("_e", "sum"), s2=("_e", lambda x: (x ** 2).sum()),
                                   sc=("scale", "mean"))
        n, s1, s2, sc = (agg[c].to_numpy() for c in ("n", "s1", "s2", "sc"))
        # within-graph (assignment-only) variance
        wv = sub[sub["_ok"]].groupby("g")["_e"].var(ddof=0).mean()

        def stats(idx):
            N = n[idx].sum()
            if N == 0:
                return (np.nan,) * 4
            b = s1[idx].sum() / N
            r = np.sqrt(s2[idx].sum() / N)
            return b, np.sqrt(max(r * r - b * b, 0)), r, r / sc[idx].mean()
        point = stats(np.arange(len(n)))
        bs = np.array([stats(rng.integers(0, len(n), len(n))) for _ in range(B)])
        lo, hi = np.nanpercentile(bs, 2.5, axis=0), np.nanpercentile(bs, 97.5, axis=0)
        row = dict(zip(group, key))
        for nm, pv, l, h in zip(("bias", "sd", "rmse", "nrmse"), point, lo, hi):
            row.update({nm: pv, nm + "_lo": l, nm + "_hi": h})
        row.update(est=est, sd_assign=float(np.sqrt(wv)), frac_defined=float(n.sum() / len(sub)), n_rep=int(len(sub)),
                   n_graphs=len(n))
        rows.append(row)
    return pd.DataFrame(rows)


def load_cache(grid: str) -> pd.DataFrame:
    """Partial results from the per-task cache (while a grid is still running)."""
    paths = glob.glob(os.path.join(RES, f"{grid}.cache", "*.parquet"))
    return pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True)


def graph_bootstrap(df: pd.DataFrame, fn, group: list[str], B: int = 400, seed: int = 0) -> pd.DataFrame:
    """Apply fn(sub_df)->dict of scalars to each group; CIs by resampling realised graphs (column g)."""
    rng = np.random.default_rng(seed)
    rows = []
    for key, sub in df.groupby(group, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        gids = sub["g"].unique()
        by = {g: s for g, s in sub.groupby("g")}
        pt = fn(sub)
        bs = []
        for _ in range(B):
            pick = rng.choice(gids, len(gids))
            bs.append(fn(pd.concat([by[g] for g in pick])))
        bs = pd.DataFrame(bs)
        row = dict(zip(group, key))
        for k, v in pt.items():
            row[k] = v
            row[k + "_lo"] = bs[k].quantile(0.025)
            row[k + "_hi"] = bs[k].quantile(0.975)
        rows.append(row)
    return pd.DataFrame(rows)
