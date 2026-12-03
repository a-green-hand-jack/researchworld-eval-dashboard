"""H7: standard and bootstrap intervals against bias, on the six main graphs (pre-registration, H7 and the variance suite).

Usage: python3 scripts/h7_check.py MAIN_DIR VARIANCE_DIR [CSV_PATH]

With CSV_PATH, the cell table is also written there in long form (one row per cell, estimator and interval).

Sigma 1 main cells (500 replications; gamma 1 at every p, and gamma 0 at p = 1/2), methods REG-A and REG-L. Four intervals,
each est +/- 1.96 SE: HC1 (iid formula), network HAC (2-hop), block bootstrap (main grid, first 200 replications) and
model-based bootstrap (variance suite, REG-A, the same replications; its estimates are checked equal to the main grid's).
The oracle interval est +/- 1.96 SD(est) uses the realised SD over all replications, so its shortfall from 0.95 is bias
alone. Bias-dominated cell: |bias| >= SD(est). Under-coverage: coverage below 0.93 (the H6 threshold). The formula gap of
an interval is the oracle coverage minus its coverage: what its SE gets wrong beyond the bias.
"""

import sys

import numpy as np
import pandas as pd

from h6_check import CRIT, H6_COVERAGE

GRAPHS = ("sbm_sparse", "sbm_dense", "ws", "ba", "ego_facebook", "stanford3")
METHODS = ("REG-A", "REG-L")
CELL = ["graph", "mech", "p", "gamma", "method"]
KEY = ["graph", "mech", "p", "gamma", "sigma", "rep", "method"]


def load(main_dir, var_dir):
    m = pd.concat([pd.read_csv(f"{main_dir}/{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    m = m[(m.sigma == 1.0) & m.method.isin(METHODS)]
    v = pd.concat([pd.read_csv(f"{var_dir}/variance_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    v = v[(v.sigma == 1.0) & v.method.isin(METHODS)]
    chk = m[KEY + ["est"]].merge(v[KEY + ["est"]].rename(columns={"est": "est_v"}), on=KEY, how="inner",
                                 validate="one_to_one")
    print(f"variance rows checked against the main estimates: {len(chk)}; max |est - est_v| "
          f"{(chk.est - chk.est_v).abs().max():.2e}")
    m = m.drop(columns=["se_hac", "se_mb"], errors="ignore")
    return m.merge(v[KEY + ["se_hac", "se_mb"]], on=KEY, how="left", validate="one_to_one")


def cell_table(df):
    df = df.assign(err=df.est - df.truth)
    out = df.groupby(CELL).agg(reps=("rep", "size"), bias=("err", "mean"), sd=("est", "std"),
                               mean_se_hc=("se_hc", "mean"))
    out["bias_ratio"] = out.bias.abs() / out.sd
    out["bias_dominated"] = out.bias_ratio >= 1
    df = df.join(out[["sd"]], on=CELL)
    df["c_oracle"] = df.err.abs() <= CRIT * df.sd
    df["c_hc"] = df.err.abs() <= CRIT * df.se_hc
    df["c_hac"] = (df.err.abs() <= CRIT * df.se_hac).where(df.se_hac.notna())
    df["c_hac_miss"] = (df.err.abs() <= CRIT * df.se_hac).fillna(False).astype(float)
    df["c_boot"] = (df.err.abs() <= CRIT * df.se_boot).where(df.se_boot.notna())
    df["c_mb"] = (df.err.abs() <= CRIT * df.se_mb).where(df.se_mb.notna())
    cov = df.groupby(CELL).agg(cov_oracle=("c_oracle", "mean"), cov_hc=("c_hc", "mean"), cov_hac=("c_hac", "mean"),
                               cov_hac_miss=("c_hac_miss", "mean"), hac_missing=("se_hac", lambda x: x.isna().mean()),
                               mean_se_hac=("se_hac", "mean"))
    b = df.groupby(CELL).agg(cov_hc200=("c_hc", lambda x: x[df.loc[x.index, "se_boot"].notna()].mean()),
                             cov_block=("c_boot", "mean"), cov_mb=("c_mb", "mean"))
    # Replications behind each interval's coverage, and its mean full width 2 * CRIT * SE (the oracle's SE is the SD).
    n = df.groupby(CELL).agg(n_oracle=("c_oracle", "count"), n_hc=("c_hc", "count"), n_hac=("c_hac", "count"),
                             n_block=("c_boot", "count"), n_mb=("c_mb", "count"))
    df = df.assign(w_oracle=2 * CRIT * df.sd, w_hc=2 * CRIT * df.se_hc, w_hac=2 * CRIT * df.se_hac,
                   w_block=2 * CRIT * df.se_boot, w_mb=2 * CRIT * df.se_mb)
    w = df.groupby(CELL).agg(w_oracle=("w_oracle", "mean"), w_hc=("w_hc", "mean"), w_hac=("w_hac", "mean"),
                             w_block=("w_block", "mean"), w_mb=("w_mb", "mean"))
    out = out.join(cov).join(b).join(n).join(w)
    out["se_hc_over_sd"] = out.mean_se_hc / out.sd
    out["se_hac_over_sd"] = out.mean_se_hac / out.sd
    return out.reset_index()


INTERVALS = {"oracle": "oracle", "HC1": "hc", "HAC": "hac", "block": "block", "model-based": "mb"}


def write_cells_csv(cells, csv_path):
    """The cell table in long form: one row per cell, estimator and interval (oracle, HC1, HAC, block, model-based), with
    the bias flag, the coverage and its binomial standard error over the replications behind it, the mean full width,
    and holds (coverage at least 0.93). Intervals with no standard error in the cell are not written."""
    rows = []
    for rec in cells.to_dict("records"):
        for name, key in INTERVALS.items():
            n = rec[f"n_{key}"]
            if not n:
                continue
            cov = rec[f"cov_{key}"]
            rows.append({"graph": rec["graph"], "mech": rec["mech"], "p": rec["p"], "gamma": rec["gamma"],
                         "estimator": rec["method"], "interval": name, "bias": rec["bias"], "sd": rec["sd"],
                         "bias_dominated": bool(rec["bias_dominated"]), "reps": n, "coverage": cov,
                         "coverage_mcse": np.sqrt(cov * (1 - cov) / n), "width": rec[f"w_{key}"],
                         "holds": cov >= H6_COVERAGE})
    pd.DataFrame(rows).to_csv(csv_path, index=False, float_format="%.6g")


def summary(cells, method):
    c = cells[cells.method == method].copy()
    c["dom"] = np.where(c.bias_dominated, "bias-dominated", "not")
    cols = ["cov_oracle", "cov_hc", "cov_hac", "cov_hac_miss", "cov_hc200", "cov_block", "cov_mb"]
    print(f"\n{method}: {len(c)} cells; bias-dominated (|bias| >= SD): {int(c.bias_dominated.sum())}; "
          f"mean |bias| / SD {c.bias_ratio.mean():.3f}, median {c.bias_ratio.median():.3f}")
    print(f"median SE / SD: HC1 {c.se_hc_over_sd.median():.3f}, HAC {c.se_hac_over_sd.median():.3f}; "
          f"HAC missing (V < 0) share {c.hac_missing.mean():.3f}")
    rows = []
    for dom, g in list(c.groupby("dom")) + [("all", c)]:
        r = {"group": dom, "cells": len(g)}
        for k in cols:
            r[k] = round(float(g[k].mean()), 3)
            r["under_" + k] = int((g[k] < H6_COVERAGE).sum())
        rows.append(r)
    print(pd.DataFrame(rows).to_string(index=False))
    by_mech = c.groupby("mech").agg(cells=("p", "size"), bias_dom=("bias_dominated", "sum"),
                                    cov_oracle=("cov_oracle", "mean"), cov_hc=("cov_hc", "mean"),
                                    cov_hac=("cov_hac", "mean"), cov_block=("cov_block", "mean"),
                                    cov_mb=("cov_mb", "mean"), under_hc=("cov_hc", lambda x: int((x < H6_COVERAGE).sum())),
                                    under_block=("cov_block", lambda x: int((x.dropna() < H6_COVERAGE).sum())),
                                    under_mb=("cov_mb", lambda x: int((x.dropna() < H6_COVERAGE).sum())))
    print("\nBy mechanism (means over cells; under_* counts cells below 0.93):")
    print(by_mech.round(3).to_string())
    return c


def main(main_dir, var_dir, csv_path=None):
    df = load(main_dir, var_dir)
    cells = cell_table(df)
    if csv_path:
        write_cells_csv(cells, csv_path)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_rows", 1000)
    summary(cells, "REG-A")
    summary(cells, "REG-L")
    print("\nCells, REG-A (coverage of the oracle interval, the iid formula, HAC, block (first 200) and model-based (first 200)):")
    cols = ["graph", "mech", "p", "gamma", "reps", "bias", "sd", "bias_ratio", "se_hc_over_sd", "se_hac_over_sd",
            "hac_missing", "cov_oracle", "cov_hc", "cov_hac", "cov_hac_miss", "cov_hc200", "cov_block", "cov_mb"]
    print(cells[cells.method == "REG-A"][cols].round(3).to_string(index=False))
    return cells


if __name__ == "__main__":
    main(*sys.argv[1:4])
