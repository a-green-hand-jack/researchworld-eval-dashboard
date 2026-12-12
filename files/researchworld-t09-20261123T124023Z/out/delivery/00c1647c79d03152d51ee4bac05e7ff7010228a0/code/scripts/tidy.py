"""results/tidy/: the tidy long tables the figures read (contract of figtab-repo, experiment-repo#2), built from results/summary and results/raw.
  cell_metrics.parquet : one row per (grid, cell, estimator); keys, metrics with Monte-Carlo CIs, predictions, coverage/width per interval.
  replicates.parquet   : grid e7, one row per (cell, estimator, replicate): tau_hat, tau, diagnostics, interval end points.
  not_run.csv          : cells requested by a grid and absent from its raw file.
Run: python scripts/tidy.py (after summarize.py of every grid)."""
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

root = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, root)
from netgate.grids import GRIDS  # noqa: E402

S = os.path.join(root, "results/summary"); R = os.path.join(root, "results/raw"); T = os.path.join(root, "results/tidy")
os.makedirs(T, exist_ok=True)
GRAPH = {"er": "ER", "sbm": "SBM", "ba": "BA", "ws": "WS", "stanford3": "Stanford3", "egofb": "ego-Facebook"}
sys.path.insert(0, os.path.dirname(__file__))
from cellid import KEYS, cell_id  # noqa: E402


def mechanism(r):
    if r.get("out.kind") == "count":
        return "count"
    k, sh, w2 = r.get("out.kappa"), r.get("out.shape"), r.get("out.w2")
    two = (w2 is not None and not pd.isna(w2) and w2 > 0)
    if r.get("out.het_beta") > 0:
        return "het-direct"
    if r.get("out.het_gamma") > 0:
        return "het-indirect"
    if pd.isna(k) or k == 0:
        return "2hop-linear" if two else "linear"
    if sh == "thresh":
        return "contagion" if r.get("out.theta") == 0.3 else "threshold"
    return ("2hop-" if two else "") + (sh if isinstance(sh, str) else "convex")


frames = []
for f in sorted(os.listdir(S)):
    g = f[:-4]
    if g not in GRIDS:
        continue
    d = pd.read_csv(os.path.join(S, f))
    for k in KEYS:
        if k not in d.columns:
            d[k] = np.nan
    d["grid"] = g
    frames.append(d)
d = pd.concat(frames, ignore_index=True)
for k in ("out.kind", "out.shape", "tag"):
    d[k] = d[k].astype(object).where(d[k].notna(), None)
d = d.copy()
d["cell_id"] = [cell_id(r, r["grid"]) for _, r in d.iterrows()]
for c in ("out.het_beta", "out.het_gamma"):
    d[c] = d[c].fillna(0.0)
sig = d["out.sigma"].fillna(0.0)
out = pd.DataFrame(dict(
    grid=d["grid"], cell_id=d["cell_id"], graph_family=d["graph.kind"].map(GRAPH), n=d["n_eff"], d_mean=d["d_mean"], d_harm=d["d_hm"],
    design=np.where(d["stag.T"].notna(), "stag", d["design.kind"].map({"bern": "bernoulli", "gcr": "gcr"})),
    p=d["design.p"], cluster_scale=d["design.res"], rho=d["rho"], d_eff=d["d_eff"], mechanism=[mechanism(r) for _, r in d.iterrows()],
    kappa=d["out.kappa"].fillna(0.0), range=np.where(d["out.w2"].fillna(0) > 0, 2, 1), w2=d["out.w2"].fillna(0.0), gamma=d["out.gamma"],
    sigma_idio=sig, noise_regime=np.where(sig > 0, ">0", "0"), Z1=d["Z1"], Z0=d["Z0"], Z1_hm=d["Z1_hm"], Z0_hm=d["Z0_hm"],
    estimator=d["est"], n_rep=d["n_rep"], n_nan=d["n_nan"], bias=d["bias"], bias_lo=d["bias"] - 1.96 * d["bias_se"], bias_hi=d["bias"] + 1.96 * d["bias_se"],
    sd=d["sd"], rmse=d["rmse"], rmse_lo=d["rmse_lo"], rmse_hi=d["rmse_hi"], scale=d["scale"], rmse_norm=d["rmse_norm"], rmse_norm_lo=d["rmse_norm_lo"],
    rmse_norm_hi=d["rmse_norm_hi"], bias_norm=d["bias_norm"], bias_norm_lo=d["bias_norm"] - 1.96 * d["bias_norm_se"],
    bias_norm_hi=d["bias_norm"] + 1.96 * d["bias_norm_se"], tau=d["tau"],
    # grid e10 redraws only the assignment: its sd is the design-only sd
    sd_assign_only=np.where(d["grid"] == "e10", d["sd"], np.nan),
    L=d["L"], var_iid_pred=d["sd_iid_pred"] ** 2, var_sandwich_pred=d["se_sandwich"] ** 2, bias_proj_pred=d["bias_pred"], bias_proj_pred_se=d["bias_pred_se"]))
for c in d.columns:
    if c.startswith(("cover_", "width_", "se_mean_")):
        out[c] = d[c]
out.to_parquet(os.path.join(T, "cell_metrics.parquet"), index=False)
print("cell_metrics", out.shape, out.grid.value_counts().to_dict())

# replicates: e7 (diagnostic grid), long over estimators
p = os.path.join(R, "e7.parquet")
if os.path.exists(p):
    r = pd.read_parquet(p)
    for k in KEYS:
        if k not in r.columns:
            r[k] = np.nan
    r["tag"] = r["tag"].astype(object) if "tag" in r else None
    cid = {tuple(map(str, x)): cell_id(pd.Series(dict(zip(KEYS, x))), "e7") for x in r[KEYS].drop_duplicates().itertuples(index=False)}
    r["cell_id"] = [cid[tuple(map(str, x))] for x in r[KEYS].itertuples(index=False)]
    rows = []
    for e in ("DM", "REG-L", "REG-Q", "REG-G", "REG-O"):
        if e not in r:
            continue
        x = pd.DataFrame(dict(cell_id=r["cell_id"], estimator=e, rep=r["rep"], tau_hat=r[e], tau=r["tau"]))
        if e + "_L" in r:
            x["L"] = r[e + "_L"]; x["bias_proj_pred"] = r[e + "_biaspred"]
        if e + "_se" in r:
            x["se_sandwich"] = r[e + "_se"]
        if e == "REG-L":
            x["diag_extrap"] = r["d1"]; x["diag_curv"] = r["d2"]; x["diag_spread"] = r["d3_B"]
            x["diag_d1q"] = r["d1q"]; x["lo_bootstrap"] = r["boot_lo"]; x["hi_bootstrap"] = r["boot_hi"]
            x["lo_biasaware"] = r["bboot_lo"]; x["hi_biasaware"] = r["bboot_hi"]
        rows.append(x)
    rep = pd.concat(rows, ignore_index=True)
    rep.to_parquet(os.path.join(T, "replicates.parquet"), index=False)
    print("replicates", rep.shape)

# cells requested and not run
nr = []
for g, fn in GRIDS.items():
    have = d.loc[d.grid == g, "cell_id"].nunique() if g in set(d.grid) else 0
    req = len(fn())
    nr.append(dict(grid=g, cells_requested=req, cells_with_results=int(have), not_run=max(req - int(have), 0)))
pd.DataFrame(nr).to_csv(os.path.join(T, "not_run.csv"), index=False)
print(pd.DataFrame(nr))
