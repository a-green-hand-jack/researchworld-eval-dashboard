"""Cell identifiers shared by tidy.py and the analysis scripts."""
import hashlib
import json

import numpy as np
import pandas as pd

KEYS = ["graph.kind", "graph.n", "graph.d", "graph.q", "graph.kw.mu", "graph.kw.rewire", "out.kind", "out.kappa", "out.shape", "out.w2", "out.theta",
        "out.sigma", "out.sigma_alpha", "out.gamma", "out.het_beta", "out.het_gamma", "design.kind", "design.p", "design.res", "stag.T", "tag"]


def cell_id(row, grid):
    d = {k: (None if pd.isna(row[k]) else (round(float(row[k]), 9) if isinstance(row[k], (int, float, np.integer, np.floating)) else str(row[k])))
         for k in KEYS if k in row.index}
    return grid + "-" + hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()[:10]


def cell_ids(df, grid):
    """cell_id of every row of a summary csv exactly as tidy.py builds it."""
    d = df.copy()
    for k in KEYS:
        if k not in d.columns:
            d[k] = np.nan
    for k in ("out.kind", "out.shape", "tag"):
        d[k] = d[k].astype(object).where(d[k].notna(), None)
    return [cell_id(r, grid) for _, r in d.iterrows()]
