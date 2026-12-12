"""Invariant checks on the tidy files (results-handoff): unique keys, replications per cell as designed, no NaN in key columns.
the tie panel has 2 x REPS (400 at K=3), see DESIGN H1b / REPRODUCE.
usage: python3 code/analysis/check_invariants.py results/tidy REPS [VALIDATION_REPS]   (REPS = replications per cell: 200 for K=3, 60 for K=10;
for results/tidy_c5 REPS = 100 and VALIDATION_REPS = 10, the number of replications of the delta_z = 1e-3 validation arm)"""
import sys, os
import pandas as pd

tidy, reps = sys.argv[1], int(sys.argv[2])
val_reps = int(sys.argv[3]) if len(sys.argv) > 3 else None
bad = 0
KEY = ["generator", "regime", "n_cal", "score_family", "score_scale", "calibration", "tie_rule", "N_votes", "zero_floor", "rep"]
for f in ("cases.parquet", "cases_dm.parquet", "cases_ties.parquet"):
    p = os.path.join(tidy, f)
    if not os.path.exists(p):
        continue
    d = pd.read_parquet(p)
    key = [k for k in KEY if k in d.columns]
    dup = int(d.duplicated(key).sum())
    cell = [k for k in key if k != "rep"]
    want = 2 * reps if "ties" in f else reps
    cnt = d.groupby(cell, dropna=False).rep.nunique()
    if val_reps is not None:   # delta_z = 1e-3 is only the validation arm in results/tidy_c5
        wantv = pd.Series(want, index=cnt.index)
        wantv[cnt.index.get_level_values("zero_floor") == 1e-3] = val_reps
        off = cnt[cnt != wantv]
    else:
        off = cnt[cnt != want]
    nanc = int(d[["coverage_given_cal", "coverage_se"]].isna().any(axis=1).sum())
    print(f"{f}: {len(d)} rows, {len(cnt)} cells, duplicate keys {dup}, cells with reps != {want}: {len(off)}, NaN coverage rows {nanc}")
    bad += dup + len(off) + nanc
for f in ("volume.parquet", "slabs.parquet"):
    p = os.path.join(tidy, f)
    if os.path.exists(p):
        d = pd.read_parquet(p)
        print(f"{f}: {len(d)} rows, exact duplicate rows {int(d.duplicated().sum())}")
        bad += int(d.duplicated().sum())
print("INVARIANTS", "FAILED" if bad else "OK")
sys.exit(1 if bad else 0)
