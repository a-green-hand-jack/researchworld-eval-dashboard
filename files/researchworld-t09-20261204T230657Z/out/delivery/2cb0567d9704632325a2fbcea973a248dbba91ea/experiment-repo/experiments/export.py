"""Assemble delivered tables from the per-block CSVs: results/cells_summary.csv (one row per cell x estimator, with MC SE,
replications and tier) and results/theory.csv (exact predictions per cell x feature map)."""
import glob
import os

import numpy as np
import pandas as pd

R = os.path.join(os.path.dirname(__file__), "..", "results")
rd = lambda f: pd.read_csv(f, keep_default_na=False, na_values=[""])
parts = []
for pat in ("core_*.csv", "design_*.csv", "public_*.csv", "nsweep_*.csv", "hajek_*.csv", "oracle_*.csv", "public_ci_*.csv"):
    for f in sorted(glob.glob(f"{R}/{pat}")):
        if "quick" in f or (pat == "public_*.csv" and "public_ci" in f):
            continue
        d = rd(f)
        d["source_file"] = os.path.basename(f)
        parts.append(d)
df = pd.concat(parts, ignore_index=True)
for c, v in (("design", "bernoulli"), ("sweep", ""), ("sweep_kind", ""), ("sweep_value", np.nan), ("n_clusters", np.nan), ("obs_per_unit", 1)):
    if c not in df:
        df[c] = v
    df[c] = df[c].where(df[c].notna(), v)
CONF = {"main", "null", "nsweep_null", "nsweep_main"}
df["tier"] = np.where(df.block.isin(CONF), "confirmatory", "exploratory")
ROLE = {"dm": "baseline", "hajek": "baseline", "oracle": "benchmark"}
df["role"] = df.est.map(ROLE).fillna("method")
FM = {"frac": "fraction", "count": "count", "both": "both", "frac_int": "interacted", "frac_quad": "fraction_quadratic",
      "twohop": "two_hop", "count_dm": "count_demeaned", "frac_deg": "fraction+logdeg", "count_deg": "count+logdeg"}
df["feature_map"] = df.est.map(FM).fillna("NA")
df["estimator"] = df.est.map(lambda e: "chin_ols" if e in FM else e)
df["normalised"] = True
df["baseline"] = np.where(df.beta_deg > 0, "degree-dependent", "flat")
df["tau_direct"] = 0.3
df["bias2"] = df.bias ** 2
df["var"] = df.sd ** 2
df["se_var"] = 2 * df.sd * df.se_sd
df.to_csv(f"{R}/cells_summary.csv", index=False)
print("cells_summary rows", len(df), df.groupby(["tier", "block"]).size().to_dict())
th = df[df.th_bias.notna()][["block", "graph", "n", "dbar", "d_harm", "d_max", "mech", "beta_deg", "sd_u", "p", "sigma", "est", "feature_map",
                              "gate", "th_bias", "th_var_iid", "th_var_sw", "leverage", "closed_var", "kappa_s", "cov010", "cov025", "sweep", "sweep_kind", "sweep_value"]]
th = th.rename(columns=dict(th_bias="bias_proj", th_var_iid="var_pred", th_var_sw="var_pred_sandwich", closed_var="var_pred_closed_form"))
th.to_csv(f"{R}/theory.csv", index=False)
print("theory rows", len(th))
