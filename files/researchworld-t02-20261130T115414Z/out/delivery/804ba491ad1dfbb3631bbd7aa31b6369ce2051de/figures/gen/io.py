"""Readers for the result tables delivered by `experiment-repo` (schema in `SCHEMA.md`).

Nothing here recomputes an estimator: confidence intervals in figures are the ones
the analysis delivers. A missing required column is an error, not a default.
"""
import json
import os
import pandas as pd

RESULTS = os.environ.get("FIGTAB_RESULTS", "results")


def read_table(name, required=()):
    for ext in ("parquet", "csv"):
        path = os.path.join(RESULTS, f"{name}.{ext}")
        if os.path.exists(path):
            try:
                df = pd.read_parquet(path) if ext == "parquet" else pd.read_csv(path)
            except pd.errors.EmptyDataError:
                raise FileNotFoundError(f"{path} is empty: not delivered yet")
            missing = [c for c in required if c not in df.columns]
            if missing:
                raise KeyError(f"{path}: missing columns {missing}")
            if name == "km_cells" and {"ci95_lo", "ci95_hi"} <= set(df.columns):
                # km_cells.ci_lo/ci_hi are 90 % (ci_level 0.90); the paper words every interval as 95 %
                df = df.assign(ci_lo=df.ci95_lo, ci_hi=df.ci95_hi, ci_level=0.95)
            return df
    raise FileNotFoundError(f"no {name}.parquet/.csv in {RESULTS}")


def write_numbers(out_pdf, numbers):
    """Write the numbers a figure shows next to it, for checking text against figure."""
    with open(os.path.splitext(out_pdf)[0] + ".numbers.json", "w") as fh:
        json.dump(numbers, fh, indent=1, default=float)
