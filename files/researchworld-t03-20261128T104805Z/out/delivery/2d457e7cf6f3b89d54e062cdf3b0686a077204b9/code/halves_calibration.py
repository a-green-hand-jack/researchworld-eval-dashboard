"""Calibration of the split-half certificate (halves.py output): does a certified top-k match the exact top-k?

Usage: python halves_calibration.py ../results/tables/halves_*.csv --out ../results/tables/halves_calibration.csv
For each file (cell and arm), budget and k: the certified share, P(top-k of the run = top-k of the target | certified)
and the rate over all runs, with a cluster-bootstrap 95% interval over instances (reruns nested in instances).
The file name gives the cell: halves_<cell>.csv, with the arm in the rows.
"""
import argparse
import os
import numpy as np
import pandas as pd

BOOT = 2000
SEED = 0


def cluster_ci(per_inst, num, den, rng):
    """Bootstrap over instances of sum(num) / sum(den), with the per-instance sums in per_inst (reruns nested)."""
    n = len(per_inst)
    a, b = per_inst[num].to_numpy(float), per_inst[den].to_numpy(float)
    draws = rng.integers(0, n, size=(BOOT, n))
    num_b, den_b = a[draws].sum(axis=1), b[draws].sum(axis=1)
    ok = den_b > 0
    if not ok.any():
        return np.nan, np.nan
    return tuple(np.percentile(num_b[ok] / den_b[ok], [2.5, 97.5]))


def summarize(path, rng):
    df = pd.read_csv(path)
    cell = os.path.basename(path).replace("halves_", "").replace(".csv", "")
    df["cert_correct"] = df["cert"] & df["correct"]
    out = []
    for (arm, budget, k), g in df.groupby(["arm", "budget", "k"]):
        per = g.groupby("inst_idx").agg(runs=("cert", "size"), cert=("cert", "sum"),
                                        cert_correct=("cert_correct", "sum"), correct=("correct", "sum"))
        cert_lo, cert_hi = cluster_ci(per, "cert", "runs", rng)
        cc_lo, cc_hi = cluster_ci(per, "cert_correct", "cert", rng)
        cert_share = per["cert"].sum() / per["runs"].sum()
        pcc = per["cert_correct"].sum() / per["cert"].sum() if per["cert"].sum() else np.nan
        out.append(dict(
            cell=cell, arm=arm, budget=budget, k=k, runs=int(per["runs"].sum()), instances=len(per),
            rows=int(g["rows"].mean()), n_certified=int(per["cert"].sum()), cert_share=round(cert_share, 3),
            cert_lo=round(cert_lo, 3), cert_hi=round(cert_hi, 3), p_correct_given_cert=round(pcc, 3),
            pcc_lo=round(cc_lo, 3), pcc_hi=round(cc_hi, 3),
            p_correct_all=round(per["correct"].sum() / per["runs"].sum(), 3)))
    return out


def certify_schema(df):
    """The certify_*.csv schema (one row per cell, arm, budget and k) for the split-half rule; the arm is a column."""
    return pd.DataFrame(dict(
        cell=df["cell"], arm=df["arm"], rule="split_half", budget=df["budget"], k=df["k"],
        certified_share=df["cert_share"], cert_lo=df["cert_lo"], cert_hi=df["cert_hi"],
        p_correct_given_certified=df["p_correct_given_cert"], lo=df["pcc_lo"], hi=df["pcc_hi"],
        n_certified=df["n_certified"], n_runs=df["runs"], n_instances=df["instances"],
        rows_per_answer=df["rows"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tables", nargs="+", help="halves_<cell>.csv files; halves_calibration.csv itself is skipped")
    ap.add_argument("--out", required=True)
    ap.add_argument("--certify", default=None, help="also write the certify_*.csv schema to this path")
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    rows = []
    for path in args.tables:
        if os.path.basename(path) == "halves_calibration.csv":
            continue
        rows += summarize(path, rng)
    df = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False)
    if args.certify:
        certify_schema(df).to_csv(args.certify, index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
