"""Loaders for experiment-repo result files. RESULTS dir: env FIGTAB_RESULTS (a checkout of
experiment-repo/results). The files are per-cell aggregates with Monte-Carlo SEs (columns bias, sd, rmse,
se_bias, se_sd, se_rmse, R); every metric drawn comes from them, none is typed in."""
import glob
import os
import subprocess
import pandas as pd

RESULTS = os.environ.get("FIGTAB_RESULTS", "/hutian/paper/results")
GRAPH_LABEL = {"er": "ER", "rr": "RR", "ba": "BA", "sbm": "SBM", "ws": "WS", "egofb": "ego-Facebook", "stanford3": "Stanford3"}


def _read(f):
    return pd.read_csv(f, keep_default_na=False, na_values=[""])


def core():
    fs = [f for f in sorted(glob.glob(f"{RESULTS}/core_*.csv")) if "quick" not in f]
    if not fs:
        raise SystemExit(f"no core_*.csv in {RESULTS}")
    df = pd.concat([_read(f) for f in fs], ignore_index=True)
    need = ["block", "graph", "n", "dbar", "mech", "beta_deg", "p", "sigma", "est", "R", "gate",
            "bias", "sd", "rmse", "se_bias", "se_sd", "se_rmse", "th_bias", "th_var_iid"]
    miss = [c for c in need if c not in df.columns]
    if miss:
        raise SystemExit(f"core: missing columns {miss}; see DATA_CONTRACT.md")
    return df


def read(name):
    return _read(f"{RESULTS}/{name}.csv")


def summary(name):
    return _read(f"{RESULTS}/summary_{name}.csv")


def provenance():
    d = os.path.dirname(RESULTS.rstrip("/"))   # paper-repo checkout (results delivered there by experiment-repo)
    try:
        c = subprocess.check_output(["git", "-C", d, "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        c = "unknown"
    return f"paper-repo commit {c} (results of experiment-repo); results dir {RESULTS}"
