"""Tidy long-format tables for the figure scripts (schema: results/README.md, section 'tidy/').
python scripts/make_tidy.py  ->  results/tidy/cell_metrics.parquet, results/tidy/replicates.parquet, results/tidy/not_run.csv
Reads results/summary/e*.csv and results/raw/e7.parquet; nothing is refitted, only renamed, combined and given Monte-Carlo CIs."""
import glob
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

root = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, root)
from netgate.grids import GRIDS, MECH  # noqa: E402

os.makedirs(os.path.join(root, "results/tidy"), exist_ok=True)
KEY = ["graph.kind", "graph.n", "graph.d", "graph.q", "graph.kw.mu", "graph.kw.rewire", "out.kind", "out.kappa", "out.shape", "out.w2", "out.sigma",
       "out.sigma_alpha", "out.gamma", "out.theta", "design.kind", "design.p", "design.res", "stag.T", "tag"]


def mech(r):
    if isinstance(r.get("tag"), str) and r["tag"] in MECH:
        return r["tag"]
    if r.get("out.kind") == "count":
        return "count"
    k = 0 if pd.isna(r.get("out.kappa")) else r["out.kappa"]
    w2 = 0 if pd.isna(r.get("out.w2")) else r["out.w2"]
    base = "linear" if k == 0 else {"thresh": "threshold"}.get(r.get("out.shape"), r.get("out.shape"))
    if base == "threshold" and r.get("out.theta") == 0.3:
        base = "contagion"
    return ("2hop-" if w2 > 0 else "") + base


def sd_ci(sd, n):
    n = np.asarray(n, float)
    lo = sd * np.sqrt((n - 1) / stats.chi2.ppf(0.975, n - 1))
    hi = sd * np.sqrt((n - 1) / stats.chi2.ppf(0.025, n - 1))
    return lo, hi


frames = []
for f in sorted(glob.glob(os.path.join(root, "results/summary/e*.csv"))):
    g = os.path.basename(f)[:-4]
    s = pd.read_csv(f)
    s["grid"] = g
    frames.append(s)
s = pd.concat(frames, ignore_index=True)
EXTRA = ["obs_err", "out.beta", "out.lam"]
for c in KEY + EXTRA:
    if c not in s.columns:
        s[c] = np.nan
s = s.copy()
# obs_err (e11), out.beta (e13), out.lam (e14) enter the id only when set, so the ids of the other grids are unchanged
s["cell_id"] = [g + "/" + hashlib.sha256(json.dumps([None if (isinstance(x, float) and np.isnan(x)) else x for x in vals] + [x for x in ex if not np.isnan(x)], default=str).encode()).hexdigest()[:10]
                for g, vals, ex in zip(s["grid"], s[KEY].astype(object).values.tolist(), s[EXTRA].astype(float).values.tolist())]
out = pd.DataFrame(dict(
    cell_id=s.cell_id, grid=s.grid, graph_family=s["graph.kind"], n=s["n_eff"].round().astype(int), d_mean=s.d_mean, d_harm=s.d_hm,
    design=pd.Series(np.where(s["stag.T"].notna(), "stag", s["design.kind"].map({"bern": "bernoulli", "gcr": "gcr"}))),
    p=s["design.p"], cluster_scale=s["design.res"], rho=s.rho, d_eff=s.d_eff,
    mechanism=[mech(r) for r in s[KEY].to_dict("records")], kappa=s["out.kappa"].fillna(0.0), range=s["out.w2"].fillna(0.0), gamma=s["out.gamma"],
    sigma_idio=s["out.sigma"], sigma_alpha=s["out.sigma_alpha"].fillna(0.0), noise_regime=((s["out.sigma"].fillna(0) + s["out.sigma_alpha"].fillna(0)) > 0).astype(int),
    Z1=s.Z1, Z0=s.Z0, Z1_harm=s.Z1_hm, Z0_harm=s.Z0_hm, estimator=s.est, n_rep=s.n_rep, n_nan=s.n_nan))
out["n_graph"] = s["graph.n"]
out["stag_T"] = s["stag.T"]
out["sbm_mu"] = s["graph.kw.mu"]; out["ws_rewire"] = s["graph.kw.rewire"]; out["thin_q"] = s["graph.q"]; out["graph_obs_err"] = s["obs_err"]
out["theta"] = s["out.theta"]; out["beta"] = s["out.beta"]; out["lam"] = s["out.lam"]
out["bias"], out["bias_lo"], out["bias_hi"] = s.bias, s.bias - 1.96 * s.bias_se, s.bias + 1.96 * s.bias_se
out["sd"] = s.sd
nn = (s.n_rep - s.n_nan.fillna(0)).clip(lower=3)
lo, hi = sd_ci(s.sd.to_numpy(), nn.to_numpy())
out["sd_lo"], out["sd_hi"] = lo, hi
out["rmse"], out["rmse_lo"], out["rmse_hi"] = s.rmse, s.rmse_lo, s.rmse_hi
out["sd_assign_only"] = np.where(s.grid == "e10", s.sd, np.nan)       # e10: graph, heterogeneity, noise frozen per cell, only the assignment redrawn
out["sd_assign_only_lo"] = np.where(s.grid == "e10", lo, np.nan); out["sd_assign_only_hi"] = np.where(s.grid == "e10", hi, np.nan)
out["scale"] = s.scale
for c in ("rmse_norm", "rmse_norm_lo", "rmse_norm_hi", "bias_norm"):
    out[c] = s[c]
out["bias_norm_lo"], out["bias_norm_hi"] = s.bias_norm - 1.96 * s.bias_norm_se, s.bias_norm + 1.96 * s.bias_norm_se
out["tau"] = s.tau
out["L"] = s.L
out["var_iid_pred"] = s.sd_iid_pred ** 2
out["var_sandwich_pred"] = s.se_sandwich ** 2
out["bias_proj_pred"], out["bias_proj_pred_se"] = s.bias_pred, s.bias_pred_se
for c in [c for c in s.columns if c.startswith(("cover_", "width_"))]:
    out[c] = s[c]
out["n_indep"] = s.get("n_indep"); out["ball2"] = s.get("ball2")
out = out.sort_values(["grid", "cell_id", "estimator"]).reset_index(drop=True)
out.to_parquet(os.path.join(root, "results/tidy/cell_metrics.parquet"), index=False)
print("cell_metrics", out.shape, out.groupby("grid").cell_id.nunique().to_dict())

# replicates: grid e7 (the pre-registered evaluation grid), one row per cell x estimator x replicate
raw = pd.read_parquet(os.path.join(root, "results/raw/e7.parquet"))
for c in KEY:
    if c not in raw.columns:
        raw[c] = np.nan
raw["cell_id"] = ["e7/" + hashlib.sha256(json.dumps([None if (isinstance(x, float) and np.isnan(x)) else x for x in vals], default=str).encode()).hexdigest()[:10]
                  for vals in raw[KEY].astype(object).values.tolist()]
rows = []
for est in ("REG-L", "REG-Q", "REG-G", "REG-O", "DM"):
    d = pd.DataFrame(dict(cell_id=raw.cell_id, estimator=est, rep=raw.rep, tau_hat=raw[est], tau=raw.tau))
    d["diag_extrap"] = raw.d1 if est == "REG-L" else (raw.d1q if est == "REG-Q" else np.nan)   # D1 (PREREG), |corner bias estimate|
    d["diag_curv"] = raw.d3_B if est == "REG-L" else np.nan                                      # D3 bound B
    d["diag_spread"] = raw.d2 if est == "REG-L" else np.nan                                      # D2
    d["L"] = raw[est + "_L"] if est + "_L" in raw else np.nan
    d["se_sandwich"] = raw[est + "_se"] if est + "_se" in raw else np.nan
    if est in ("REG-L", "REG-Q", "REG-G", "REG-O"):
        d["lo_sandwich"], d["hi_sandwich"] = raw[est] - 1.96 * raw[est + "_se"], raw[est] + 1.96 * raw[est + "_se"]
    if est == "REG-L":
        d["lo_bootstrap"], d["hi_bootstrap"] = raw.boot_lo, raw.boot_hi
        d["lo_blockboot"], d["hi_blockboot"] = raw.bboot_lo, raw.bboot_hi
        hw = 1.96 * raw["REG-L_se"] + raw.d3_B
        d["lo_biasaware"], d["hi_biasaware"] = raw[est] - hw, raw[est] + hw
    rows.append(d)
rep = pd.concat(rows, ignore_index=True)
rep.to_parquet(os.path.join(root, "results/tidy/replicates.parquet"), index=False)
print("replicates", rep.shape)

# cells requested but not run
nr = []
for g, fn in GRIDS.items():
    have = set(out.loc[out.grid == g, "cell_id"].unique())
    nr.append(dict(grid=g, requested=len(fn()), run=len(have)))
nr = pd.DataFrame(nr)
nr["not_run"] = (nr.requested - nr.run).clip(lower=0)
nr.to_csv(os.path.join(root, "results/tidy/not_run.csv"), index=False)
print(nr)
