"""usage: run_split.py <benchmark> <outdir> [--config prespec.json] [--regimes iid,frontier,family] [--seeds N] [--splits id1,id2]"""
import sys, os, argparse, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src import data, splits, config, runner
ap = argparse.ArgumentParser()
ap.add_argument("bench"); ap.add_argument("outdir")
ap.add_argument("--config"); ap.add_argument("--regimes", default="iid,frontier,family")
ap.add_argument("--seeds", type=int); ap.add_argument("--splits")
a = ap.parse_args()
cfg = config.load(a.config)
if a.seeds: cfg["seeds"] = a.seeds
os.makedirs(a.outdir, exist_ok=True)
Y, names = data.load(a.bench)
sps, fams = splits.make_splits(a.bench, Y, names)
for sp in sps:
    if sp["regime"] not in a.regimes.split(","): continue
    if a.splits and sp["split_id"] not in a.splits.split(","): continue
    runner.run_split(a.bench, sp, Y, names, fams, cfg, a.outdir, log=lambda s: print(s, flush=True))
