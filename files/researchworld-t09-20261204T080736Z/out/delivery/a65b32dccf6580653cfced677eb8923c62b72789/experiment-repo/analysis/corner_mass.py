"""Outcome-free exposure shape of every e4_design / e4b_wide cell, from the design draws alone (Outline rev. 11, review 6): the share of units whose realised
exposure x (fraction of treated neighbours; 0 for isolates) is above 0.8 (`share_hi`, treated end) and below 0.2 (`share_lo`, control end), the SD of x over
units (`sd_x`) and its mean (`mean_x`), each averaged over the R replications of the cell. The assignments are redrawn with the cell's own seeds
(stream 0 of SeedSequence([stable_int(key), rep, 0]), as in gatelib.runner.run_cell), so they are the assignments the results were computed on; `--check`
re-runs two replications of the `dim` estimator on a cell and compares with the stored per-case file. Output: results/summary/e4_corner_mass_cells.csv.
Usage: python3 analysis/corner_mass.py [--procs N] [--check]"""
import os, sys, json, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
from multiprocessing import Pool
import common as C
from gatelib import runner, designs

GRIDS = ("e4_design", "e4b_wide")

def one(args):
    grid, i, s = args
    inst = C.build_instance(s); des, lab = C.build_design(s, inst)
    h = runner.stable_int(*s["key"]); hi = lo = sd = mn = 0.0; his = []
    R = s["R"]
    for r in range(R):
        z = des.draw(inst.n, np.random.default_rng(np.random.SeedSequence([h, r, 0])))
        x = designs.Exposure(inst, z).x
        a, b = float((x > 0.8).mean()), float((x < 0.2).mean()); his.append(a)
        hi += a; lo += b; sd += float(x.std()); mn += float(x.mean())
    return dict(grid=grid, cell="cell_%05d.parquet" % i, R=R, share_hi=hi / R, share_lo=lo / R, sd_x=sd / R, mean_x=mn / R, share_hi_sd_rep=float(np.std(his, ddof=1)))

def check(grid, i):
    """two replications of `dim` on every outcome of one cell, against the stored parquet rows (same z and noise streams)."""
    s = json.load(open(os.path.join(C.RES, grid, "specs.json")))[i]
    inst = C.build_instance(s); des, lab = C.build_design(s, inst)
    df = runner.run_cell(inst, des, C.build_outcomes(s["outcomes"]), ["dim"], 2, key=_key(s))
    old = pd.read_parquet(os.path.join(C.RES, grid, "cell_%05d.parquet" % i), columns=["rep", "outcome", "estimator", "est"])
    old = old[(old.estimator == "dim") & (old.rep < 2)]
    m = df.merge(old, on=["rep", "outcome", "estimator"], suffixes=("", "_old"))
    return len(m), float((m.est - m.est_old).abs().max())

def _key(s):
    # specs.json stores the key as a list (tuples became lists, nested tuples of pairs too); the original is a nested tuple
    def t(v): return tuple(t(u) for u in v) if isinstance(v, list) else v
    return t(s["key"])

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--procs", type=int, default=4); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    if a.check:
        for grid, i in (("e4_design", 0), ("e4_design", 150), ("e4b_wide", 0), ("e4b_wide", 40)):
            print(grid, i, check(grid, i))
        sys.exit()
    jobs = []
    for grid in GRIDS:
        for i, s in enumerate(json.load(open(os.path.join(C.RES, grid, "specs.json")))):
            s["key"] = _key(s); jobs.append((grid, i, s))
    with Pool(a.procs) as pool: rows = pool.map(one, jobs, chunksize=4)
    out = pd.DataFrame(rows); out.to_csv(os.path.join(C.RES, "summary", "e4_corner_mass_cells.csv"), index=False, float_format="%.5g")
    print(len(out), "cells"); print(out.describe().round(3).to_string())
