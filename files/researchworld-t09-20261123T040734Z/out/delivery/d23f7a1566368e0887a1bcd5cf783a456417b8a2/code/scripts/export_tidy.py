"""Tidy long-format tables for the figure scripts (data contract of experiment-repo#2).
python3 scripts/export_tidy.py  ->  results/tidy/cell_metrics.parquet   one row per (grid, cell, estimator)
                                    results/tidy/replicates.parquet     one row per (grid, cell, estimator, replicate), grids e3c, e6, e7
Reads results/summary/*.csv and results/raw/*.parquet only (nothing is recomputed); the fig1 table is results/fig1_corner.parquet and
the provenance (incl. cells requested but not run) is results/provenance.json. Schema: results/README.md section `tidy`."""
import glob
import hashlib
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from netgate.summ import CELL  # noqa: E402

FAMILY = dict(er="ER", sbm="SBM", ba="BA", ws="WS", stanford3="Stanford3", egofb="ego-Facebook")
EST = {"REG-Lc": "REG-Lcount", "REG-GBM": "REG-ML-boost", "REG-GCN": "REG-ML-GCN", "HAJEK": "Hajek", "REPEAT-REG": "REG-L-repeated"}


def est_name(e):
    if e in EST:
        return EST[e]
    if e.startswith("HAJEK-r"):
        return "Hajek-delta" + e[7:]
    if e == "STAG-REG":
        return "STAG"
    return e


def cell_id(df, grid):
    sub = df.reindex(columns=CELL)
    def fmt(v):
        if isinstance(v, str):
            return v
        return "" if pd.isna(v) else "%.10g" % float(v)
    key = ["|".join(fmt(v) for v in row) for row in sub.itertuples(index=False)]
    return [grid + "-" + hashlib.sha1(k.encode()).hexdigest()[:10] for k in key]


def mechanism(r):
    t = r.get("tag")
    if isinstance(t, str) and t and not re.fullmatch(r"e\d+[a-z]?", t):
        return t
    if r.get("out.kind") == "count":
        return "count"
    if r.get("out.het_beta", 0) and r.get("out.het_beta") == r.get("out.het_beta"):
        return "het-direct"
    if r.get("out.het_gamma", 0) and r.get("out.het_gamma") == r.get("out.het_gamma"):
        return "het-indirect"
    k, sh, w2 = r.get("out.kappa"), r.get("out.shape"), r.get("out.w2")
    two = (w2 == w2) and w2 and w2 > 0
    if k == 0 or k != k:
        return "2hop-linear" if two else "linear"
    if sh == "thresh":
        return "contagion" if r.get("out.theta") == 0.3 else "threshold"
    base = "convex" if sh == "convex" else sh if isinstance(sh, str) else "convex"
    return "2hop-" + base if two else base


def sd_ci(sd, n):
    # normal-theory half width for an sd from n replicates (Gaussian errors; kurtosis not corrected)
    h = 1.96 * sd / np.sqrt(2 * np.maximum(n - 1, 1))
    return sd - h, sd + h


def cell_metrics():
    out = []
    for f in sorted(glob.glob("results/summary/e[0-9]*.csv")):
        grid = os.path.basename(f)[:-4]
        s = pd.read_csv(f)
        if "est" not in s:
            continue
        s["tag"] = s["tag"] if "tag" in s else np.nan
        t = pd.DataFrame(dict(grid=grid, cell_id=cell_id(s, grid)))
        t["graph_family"] = s["graph.kind"].map(FAMILY)
        t["n"] = s["n_eff"].round().astype(int)
        for a, b in (("d_mean", "d_mean"), ("d_harm", "d_hm"), ("rho", "rho"), ("d_eff", "d_eff"), ("Z1", "Z1"), ("Z0", "Z0"),
                     ("Z1_hm", "Z1_hm"), ("Z0_hm", "Z0_hm")):
            t[a] = s[b] if b in s else np.nan
        t["design"] = s["design.kind"].map(dict(bern="bernoulli", gcr="gcr"))
        t["p"] = s["design.p"]
        t["cluster_scale"] = s["design.res"] if "design.res" in s else np.nan
        t["mechanism"] = s.apply(mechanism, axis=1)
        for a, b in (("kappa", "out.kappa"), ("range", "out.w2"), ("gamma", "out.gamma"), ("sigma_idio", "out.sigma"),
                     ("sigma_alpha", "out.sigma_alpha"), ("graph_q", "graph.q"), ("stag_T", "stag.T")):
            t[a] = s[b] if b in s else np.nan
        t["noise_regime"] = np.where(t.sigma_idio.fillna(0) + t.sigma_alpha.fillna(0) > 0, ">0", "0")
        t["estimator"] = s["est"].map(est_name)
        t["n_rep"] = s["n"]
        t["tau"] = s["tau"] if "tau" in s else np.nan
        t["scale"] = s["scale"]
        for m in ("bias", "rmse", "rmse_norm", "bias_norm"):
            t[m] = s[m]
        t["bias_lo"], t["bias_hi"] = s["bias"] - 1.96 * s["bias_se"], s["bias"] + 1.96 * s["bias_se"]
        t["bias_norm_lo"], t["bias_norm_hi"] = s["bias_norm"] - 1.96 * s["bias_norm_se"], s["bias_norm"] + 1.96 * s["bias_norm_se"]
        t["rmse_lo"], t["rmse_hi"], t["rmse_norm_lo"], t["rmse_norm_hi"] = s["rmse_lo"], s["rmse_hi"], s["rmse_norm_lo"], s["rmse_norm_hi"]
        t["sd"] = s["sd"]
        t["sd_lo"], t["sd_hi"] = sd_ci(s["sd"], s["n"])
        t["n_nan"] = s["n_nan"]
        # sd with assignment redrawn only: grid e10 (graph, heterogeneity, noise frozen per cell); NaN elsewhere
        t["sd_assign_only"] = s["sd"] if grid == "e10" else np.nan
        t["L"] = s["L"] if "L" in s else np.nan
        t["var_iid_pred"] = s["sd_iid_pred"] ** 2 if "sd_iid_pred" in s else np.nan
        t["var_sandwich_pred"] = s["se_sandwich"] ** 2 if "se_sandwich" in s else np.nan
        t["bias_proj_pred"] = s["bias_pred"] if "bias_pred" in s else np.nan
        t["bias_proj_pred_se"] = s["bias_pred_se"] if "bias_pred_se" in s else np.nan
        for c in s.columns:
            if c.startswith(("cover_", "width_", "se_mean_")):
                t[c] = s[c]
        for c in ("ball2", "n_indep"):
            t[c] = s[c] if c in s else np.nan
        out.append(t)
    df = pd.concat(out, ignore_index=True)
    cov = [c for c in df.columns if c.startswith(("cover_", "width_", "se_mean_"))]
    return df[[c for c in df.columns if c not in cov] + sorted(cov)]


def replicates():
    out = []
    for grid in ("e3c", "e6", "e7"):
        f = f"results/raw/{grid}.parquet"
        if not os.path.exists(f):
            continue
        r = pd.read_parquet(f)
        cid = cell_id(r, grid)
        ests = [c for c in r.columns if (c in ("DM", "HT", "HAJEK") or c.startswith(("HAJEK-r", "REG-"))) and not c.endswith(("_se", "_se_iid", "_biaspred", "_L"))]
        for e in ests:
            t = pd.DataFrame(dict(grid=grid, cell_id=cid, estimator=est_name(e), rep=r["rep"], tau_hat=r[e], tau=r["tau"]))
            if grid == "e7" and e in ("REG-L", "REG-Q"):
                se = r[e + "_se"]
                t["diag_extrap"] = r["d1"] if e == "REG-L" else r["d1q"]
                t["diag_spread"] = r["d2"] if e == "REG-L" else np.nan
                t["diag_curv"] = r["d3_B"] if e == "REG-L" else np.nan
                t["leverage_se_iid"] = r[e + "_se_iid"]
                t["se_sandwich"] = se
                t["lo_sandwich"], t["hi_sandwich"] = r[e] - 1.96 * se, r[e] + 1.96 * se
                if e == "REG-L":
                    t["lo_bootstrap"], t["hi_bootstrap"] = r["boot_lo"], r["boot_hi"]
                    t["lo_blockboot"], t["hi_blockboot"] = r["bboot_lo"], r["bboot_hi"]
                    t["lo_biasaware"], t["hi_biasaware"] = r[e] - 1.96 * se - r["d3_B"], r[e] + 1.96 * se + r["d3_B"]
                t["sd_y"] = r["sd_y"]
            out.append(t)
    return pd.concat(out, ignore_index=True)


if __name__ == "__main__":
    os.makedirs("results/tidy", exist_ok=True)
    cm = cell_metrics()
    cm.to_parquet("results/tidy/cell_metrics.parquet", index=False)
    print("cell_metrics", cm.shape, cm.groupby("grid").size().to_dict())
    rp = replicates()
    rp.to_parquet("results/tidy/replicates.parquet", index=False)
    print("replicates", rp.shape, rp.groupby("grid").size().to_dict())
