"""Loading of experiment-repo's aggregated results (results/cells.csv, results/status.csv).

Column meaning is documented in experiment-repo's issue #5 and code/README.md. A figure never
reads raw replications except where it says so; every plotted number is a cell-summary column.
"""
import os
import pandas as pd

RESULTS = os.environ.get("GATE_RESULTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results"))


def cells(path=None):
    return pd.read_csv(path or os.path.join(RESULTS, "cells.csv"))


def status(path=None):
    return pd.read_csv(path or os.path.join(RESULTS, "status.csv"))


def select(df, **eq):
    """Rows where every column equals the given value (a list means 'is in')."""
    m = pd.Series(True, index=df.index)
    for k, v in eq.items():
        m &= df[k].isin(v) if isinstance(v, (list, tuple, set)) else (df[k] == v)
    return df[m]
