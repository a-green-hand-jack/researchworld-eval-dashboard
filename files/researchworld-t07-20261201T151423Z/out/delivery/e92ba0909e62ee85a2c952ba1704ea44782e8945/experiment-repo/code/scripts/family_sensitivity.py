#!/usr/bin/env python3
"""Sensitivity of the headline cell to the family heuristic: block by ORGANISATION only (the part of the model name before
the first '/' or '_'; all models of one organisation are one family), which is stricter than the grid's organisation + first
name token.  Same split/partition seeds, same code, family-blocked interpolation, S = all, k in {10, 50}; a method subset.
Writes raw npz files in the layout aggregate.py reads (so aggregate.py --raw <out> scores them).  Benchmarks without model
names (legalbench) have no family structure and are skipped.

usage: family_sensitivity.py --bench bbh --parts 0-19 [--out /hutian/results_fs_org]
"""
import argparse, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import data, runner

METHODS = ["SRS", "SRS_CAL_ISO", "SRC_MEAN", "KNN_PLAIN", "BESTK", "AP", "TINY_GP", "SRS_DIFF", "SADE"]


def org_of(name):
    if "/" in name:
        return name.split("/", 1)[0].lower()
    if "_" in name:
        return name.split("_", 1)[0].lower()
    return name.lower()


ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True)
ap.add_argument("--parts", default="0-19")
ap.add_argument("--out", default="/hutian/results_fs_org")
a = ap.parse_args()
d = data.load(a.bench)
assert d["has_names"], "no model names: no family structure"
d["fam"] = np.array([org_of(n) for n in d["names"]])
lo, hi = map(int, a.parts.split("-"))
t0 = time.time()
for part in range(lo, hi + 1):
    path = os.path.join(a.out, a.bench, f"interp_Sall_p{part}.npz")
    if os.path.exists(path):
        continue
    runner.run_cell(a.bench, "interp", None, part, path + ".tmp.npz", ks=(10, 50), methods=METHODS, data_override=d, verbose=False)
    os.replace(path + ".tmp.npz", path)
    print(f"HUTIAN_PROGRESS {a.bench} p={part} {time.time()-t0:.0f}s", flush=True)
