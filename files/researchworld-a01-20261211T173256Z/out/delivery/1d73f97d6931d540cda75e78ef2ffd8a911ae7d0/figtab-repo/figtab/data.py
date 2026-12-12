"""Loading of experiment-repo results with provenance (commit of the results used)."""
import os, subprocess, json
import numpy as np, pandas as pd

def results_dir(arg=None):
    """RESULTS_DIR argument, else $LTB_RESULTS, else results/ of the delivery this script sits in (paper-repo: figures/gen/../../results), else the experiment-repo checkout."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "results")
    return arg or os.environ.get("LTB_RESULTS") or (here if os.path.isdir(here) else "/hutian/experiment-repo/results")

def provenance(res):
    root = os.path.dirname(os.path.abspath(res))
    try: sha = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    except Exception: sha = "unknown"
    return {"experiment_repo_commit": sha}

def rd(res, name, **kw):
    return pd.read_csv(os.path.join(res, name), **kw)

def targets_ok(df):
    """Targets not already first under the rule (own_rank > 1), as results/README.md prescribes for medians."""
    return df[df.own_rank > 1]

def qinf(x, q):
    """Quantile that treats inf (infeasible) as the largest value; 'inverted_cdf' needs no interpolation through inf."""
    x = np.asarray(x, float)
    return np.quantile(x, q, method="inverted_cdf") if len(x) else np.nan

def with_rank(e3, e1):
    """Attach own_rank (rank under the rule on the board) to a long table that lacks it."""
    r = e1[["target", "rule", "own_rank"]].drop_duplicates()
    return e3.merge(r, on=["target", "rule"], how="left")
