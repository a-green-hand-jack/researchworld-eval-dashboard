"""Assertions on a grid's summary (results/summary/<grid>_cells.csv) against the grid's specs (results/<grid>/specs.json):
every planned cell present exactly once per (outcome, estimator), reps per row = planned R (valid + NaN), no key column missing,
rates in [0,1], widths > 0. Prints counts that matter downstream (NaN reps, undefined SEs). Usage: check_summaries.py <grid> [<grid> ...]"""
import os, sys, json
import numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")

def check(grid):
    specs = json.load(open(os.path.join(ROOT, grid, "specs.json")))
    s = pd.read_csv(os.path.join(ROOT, "summary", grid + "_cells.csv"), keep_default_na=False, na_values=[""])
    assert set(s.cell) == {f"cell_{i:05d}.parquet" for i in range(len(specs))}, f"{grid}: cell set differs from specs ({s.cell.nunique()} vs {len(specs)})"
    assert not s.duplicated(["cell", "outcome", "estimator"]).any(), f"{grid}: duplicated (cell, outcome, estimator)"
    for k in ("graph", "outcome", "estimator"): assert s[k].notna().all() and (s[k] != "").all(), f"{grid}: missing {k}"
    planned = {f"cell_{i:05d}.parquet": sp["R"] for i, sp in enumerate(specs)}
    tot = s.R + s.n_nan
    assert (tot == s.cell.map(planned)).all(), f"{grid}: R + n_nan differs from the planned R in {(tot != s.cell.map(planned)).sum()} rows"
    nrows = sum(len(sp["outcomes"]) for sp in specs)  # per estimator listed in the spec (estimators not run in a cell are absent)
    for c in [c for c in s.columns if c.startswith(("cov_", "def_"))]:
        v = s[c].dropna(); assert ((v >= 0) & (v <= 1)).all(), f"{grid}: {c} outside [0,1]"
    for c in [c for c in s.columns if c.startswith("width_")]:
        v = s[c].dropna(); assert (v > 0).all(), f"{grid}: {c} not positive"
    for c in ("sd", "rmse", "bias_se"):
        v = s[c].dropna(); assert (v >= 0).all() and np.isfinite(v).all(), f"{grid}: {c} not finite/non-negative"
    out = dict(grid=grid, cells=len(specs), rows=len(s), planned_R=sorted(set(planned.values())), rows_with_nan_reps=int((s.n_nan > 0).sum()),
               rows_all_nan=int((s.R < 2).sum()), min_R=int(s.R.min()))
    for c in [c for c in s.columns if c.startswith("def_")]: out["min_" + c] = round(float(s[c].min()), 3); out["rows_" + c + "<1"] = int((s[c] < 1).sum())
    print(json.dumps(out)); return out

def check_c3(grid):
    """c3_paired_<grid>.csv: one row per (graph, design, p, outcome, A, B) (a reader counting rows must not double-count), SE > 0 unless identical, verdict follows the 2-SE rule."""
    r = pd.read_csv(os.path.join(ROOT, "summary", f"c3_paired_{grid}.csv"), keep_default_na=False, na_values=[""])
    k = ["graph", "design", "p", "outcome", "A", "B"]
    assert not r.duplicated(k).any(), f"c3 {grid}: {int(r.duplicated(k).sum())} duplicate (graph, design, p, outcome, A, B) rows"
    assert (r.n_pairs >= 20).all() and ((r.dlog_se > 0) | (r.verdict == "identical")).all()
    dec = r[r.verdict != "identical"]
    assert ((dec.verdict == "A_wins") == (dec.dlog_rmse < -2 * dec.dlog_se)).all() and ((dec.verdict == "A_loses") == (dec.dlog_rmse > 2 * dec.dlog_se)).all()
    if "equivalent" in r: assert (r.equivalent == (r.dlog_rmse.abs() < 0.05)).all()
    out = dict(c3=grid, rows=len(r), duplicates=0, verdicts=r.verdict.value_counts().to_dict()); print(json.dumps(out)); return out

def check_corner():
    """e4_corner_mass_cells.csv: one row per e4_design / e4b_wide cell, shares in [0, 1], hi + lo <= 1; c4_corner_mass.csv, c4_instance_ratios.csv key uniqueness."""
    r = pd.read_csv(os.path.join(ROOT, "summary", "e4_corner_mass_cells.csv"))
    n = {g: len(json.load(open(os.path.join(ROOT, g, "specs.json")))) for g in ("e4_design", "e4b_wide")}
    assert not r.duplicated(["grid", "cell"]).any() and r.groupby("grid").size().to_dict() == n, (r.groupby("grid").size().to_dict(), n)
    assert r.share_hi.between(0, 1).all() and r.share_lo.between(0, 1).all() and (r.share_hi + r.share_lo <= 1 + 1e-9).all()
    i = pd.read_csv(os.path.join(ROOT, "summary", "c4_instance_ratios.csv"))
    assert not i.duplicated(["grid", "cell", "outcome"]).any() and (~i.outcome.isin(["lin", "lin0"])).all() and i.abs_bias_ratio.notna().all()
    out = dict(corner_mass=len(r), instance_ratio_rows=len(i), by_grid=n); print(json.dumps(out)); return out

if __name__ == "__main__":
    for g in sys.argv[1:]: check_c3(g[3:]) if g.startswith("c3:") else check_corner() if g == "corner" else check(g)
