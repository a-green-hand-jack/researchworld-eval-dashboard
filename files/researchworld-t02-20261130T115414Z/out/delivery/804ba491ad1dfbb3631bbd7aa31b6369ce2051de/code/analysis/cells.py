"""Per-cell Kaplan-Meier medians with bootstrap intervals  ->  results/km_cells.csv

A cell = one (arch, width, f, eta, lambda, param, alpha_init, arm, seed_set) of results/runs.csv with its runs (one per seed).
Metrics: delta_tau, delta_steps, t_gen (see analysis/common.py for the definitions and the censoring convention).
usage (repo root): python3 code/analysis/cells.py [--B 2000]
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import common as C

KEYS = ["arch", "width", "params", "p", "op", "f", "eta", "lam", "eta_lam", "param", "alpha_init", "arm", "seed_set", "tag"]


def km_cells(R, B=2000):
    R = R[(R.task == "op") & R.ev_at.isna()]                # structured task, no intervention event (interventions are tabulated separately)
    rows = []
    for key, g in R.groupby(KEYS, dropna=False):
        base = dict(zip(KEYS, key)); base.update(n_runs=len(g), t_cap=int(g.t_cap.iloc[0]),
                                                  classes="".join(f"{k}:{int(v)} " for k, v in sorted(g.regime_class.value_counts().items())).strip())
        for metric in ("delta_tau", "delta_steps", "t_gen"):
            r = C.km_boot(g, metric, B=B); rows.append({**base, "metric": metric, **r, "ci_level": 0.90})      # ci_lo/ci_hi: 90 % percentile; ci95_lo/ci95_hi: 95 %; geomean: only where no run is censored
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    R = C.load_runs(os.path.join(root, "results", "runs.csv"))
    out = km_cells(R, a.B); out.to_csv(os.path.join(root, "results", "km_cells.csv"), index=False)
    print(len(out), "rows ->", "results/km_cells.csv")


if __name__ == "__main__":
    main()
