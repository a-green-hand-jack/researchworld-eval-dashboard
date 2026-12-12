"""Concatenate the shards of one run_grid.py grid (--shard i/m; cell ids are global, so rows do not collide) into one stem.
Usage: merge_shards.py [--boot-from PAIREDSTEMS(comma separated)] [--boot-protocols-from PAIREDSTEMS] OUTSTEM SHARDSTEM [SHARDSTEM ...]  (a stem = path without _cells/_reps/_protocols.parquet)
--boot-from: replace the kind=boot rows of the merged reps file by the boot rows of the (merged) paired-bootstrap run(s) (same grid, run with --boot-paired, delta only);
the protocol rows keep their own bootstrap rows.  The replaced rows are exactly the Delta pool-level rows (summarize.py, fits.py read them)."""
import sys, os, pandas as pd
args = sys.argv[1:]; bootfrom = None; bootprot = None
if args[0] == "--boot-from": bootfrom = args[1].split(","); args = args[2:]
if args[0] == "--boot-protocols-from": bootprot = args[1].split(","); args = args[2:]
out, shards = args[0], args[1:]
for part in ["cells", "reps", "protocols"]:
    fs = [f"{s}_{part}.parquet" for s in shards if os.path.exists(f"{s}_{part}.parquet")]
    if not fs: continue
    d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    if part == "cells": d = d.sort_values("id").reset_index(drop=True); assert d.id.is_unique
    if part == "reps" and bootfrom:
        pb = pd.concat([pd.read_parquet(f"{s}_reps.parquet") for s in bootfrom], ignore_index=True)
        pb = pb[pb.kind == "boot"]; d = pd.concat([d[d.kind != "boot"], pb], ignore_index=True); assert set(pb.cell_id) == set(d.cell_id)
    if part == "protocols" and bootprot:     # the kind=boot protocol rows come from the paired-bootstrap run(s) (--boot-paired --boot-protocols) instead
        pp = pd.concat([pd.read_parquet(f"{s}_protocols.parquet") for s in bootprot], ignore_index=True)
        d = pd.concat([d[d.kind != "boot"], pp[pp.kind == "boot"]], ignore_index=True)
    d.to_parquet(f"{out}_{part}.parquet"); print(part, len(d))
