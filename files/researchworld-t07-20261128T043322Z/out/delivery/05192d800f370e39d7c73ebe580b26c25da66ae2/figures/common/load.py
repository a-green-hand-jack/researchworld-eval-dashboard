"""Read result files of experiment-repo (results/*.csv) and normalise column names.

Generators never recompute results; this only renames columns (sel/est/param -> selection/estimator/regime_param)
and fills the pooled `regime_param` when a file does not carry it.
"""
import os, sys
import pandas as pd

RENAME = {"sel": "selection", "est": "estimator", "param": "regime_param"}


def results_dir(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) > 1:
        return argv[1]
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", "..", "results")


def read(name, rdir):
    path = os.path.join(rdir, name)
    if not os.path.exists(path):
        sys.exit(f"missing result file {path}")
    df = pd.read_csv(path).rename(columns=RENAME)
    if "regime" in df.columns and "regime_param" not in df.columns:
        df["regime_param"] = "ALL"
    return df
