"""Shared helper of analyze_bstar.py / analyze_h10b.py: the oracle curvature M* of a cell."""
import numpy as np
import pandas as pd
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from netgate.outcomes import shape_h  # noqa: E402


def max_curv(row):
    if row["out.kind"] == "count":
        return 0.0
    k, sh = row["out.kappa"], row["out.shape"]
    w2 = 0.0 if pd.isna(row["out.w2"]) else row["out.w2"]
    k = 0.0 if pd.isna(k) else k
    if k == 0:
        return 0.0
    g = np.linspace(0, 1, 4001)
    th = 0.5 if pd.isna(row.get("out.theta")) else row["out.theta"]
    h2 = np.abs(np.diff(shape_h(g, sh, th), 2) / (g[1] - g[0]) ** 2)
    return float(row["out.gamma"] * (1 - w2) * k * h2.max())
