"""Measured explainer time of the repeat-run grid (stage 1) and of phi_lim (stage 2), from the per-run `secs`
recorded by run_grid.py / philim.py (n_chunks = result files = jobs; wall-clock of one explainer call, 1 core; excludes job start-up, model loading
and the analysis). Writes results/compute_by_cell.csv and prints totals.
usage: python3 run/compute_report.py $SHAPREL_OUT ../results"""
import glob, os, re, sys
import numpy as np, pandas as pd

out, res = sys.argv[1], sys.argv[2]
rows = []
for f in sorted(glob.glob(os.path.join(out, "runs", "*.npz"))):
    z = np.load(f)
    cell, ex, proto = re.match(r"(.*)_(shap_default|shap_l1off)_([FR])_\d+-\d+$", os.path.basename(f)[:-4]).groups()
    s = z["secs"].astype(np.float64)
    # stalls: single explainer calls whose wall time is > 10x the median of their budget and > 60 s (2.6-3.3 h each, one per job, a pause of
    # the host, not computation: the same run re-timed takes seconds); their excess over that median is removed in cpu_hours_excl_stalls
    med = np.broadcast_to(np.median(s, axis=(0, 2), keepdims=True), s.shape)
    bad = (s > 10 * med) & (s > 60)
    clean = s.sum() - (s[bad] - med[bad]).sum()
    rows.append(dict(cell=cell, explainer=ex, protocol=proto, stage="grid", n_runs=s.size, cpu_hours=s.sum() / 3600,
                     cpu_hours_excl_stalls=clean / 3600, n_stalls=int(bad.sum()),
                     max_run_secs=s.max(), n_chunks=1, max_chunk_hours=clean / 3600))
for f in sorted(glob.glob(os.path.join(out, "lim", "*.npz"))):
    s = np.load(f)["secs"].astype(np.float64)
    rows.append(dict(cell=os.path.basename(f)[:-4], explainer="shap_default", protocol="F", stage="phi_lim", n_runs=s.size,
                     cpu_hours=s.sum() / 3600,
                     cpu_hours_excl_stalls=s.sum() / 3600, n_stalls=0, max_run_secs=s.max(), n_chunks=1,
                     max_chunk_hours=s.sum() / 3600))
d = pd.DataFrame(rows).groupby(["stage", "cell", "explainer", "protocol"], as_index=False).agg(
    n_runs=("n_runs", "sum"), cpu_hours=("cpu_hours", "sum"),
    cpu_hours_excl_stalls=("cpu_hours_excl_stalls", "sum"), n_stalls=("n_stalls", "sum"), max_run_secs=("max_run_secs", "max"),
    n_chunks=("n_chunks", "sum"), max_chunk_hours=("max_chunk_hours", "max"))
d["cpu_hours"] = d["cpu_hours"].round(3); d["cpu_hours_excl_stalls"] = d["cpu_hours_excl_stalls"].round(3); d["max_chunk_hours"] = d["max_chunk_hours"].round(3)
d.to_csv(os.path.join(res, "compute_by_cell.csv"), index=False)
print(d.groupby(["stage", "protocol", "explainer"])["cpu_hours"].sum().round(2))
print(d.groupby("stage")[["cpu_hours", "cpu_hours_excl_stalls", "n_stalls"]].sum().round(2))
print(d.groupby("cell")["cpu_hours"].sum().round(2).sort_values())
