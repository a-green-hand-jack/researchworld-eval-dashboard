"""Concatenate chunked cell files and write results/summary_mean.csv, results/summary_quant.csv (+ raw per-rep widths for figures).
usage: aggregate.py [cells_dir]"""
import sys, glob, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from calppi.paths import RESULTS
import numpy as np, pandas as pd
from calppi.summarize import load, summarize_mean, summarize_quant

cdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RESULTS, "cells")
groups = collections.defaultdict(list)
for p in sorted(glob.glob(f"{cdir}/*.npz")):
    m = re.match(r".*/(.+)_n(\d+)_N(\d+)_(\w+)_s(\d+)_r(\d+)\.npz", p)
    groups[(m[1], int(m[2]), int(m[3]), m[4], int(m[5]))].append((int(m[6]), p))
import os, json
os.makedirs(os.path.join(RESULTS, 'perrep'), exist_ok=True)
M, Q = [], []
for key, lst in groups.items():
    lst.sort(); outs = []
    for r0, p in lst:
        o, meta = load(p); outs.append(o)
    out = {k: np.concatenate([o[k] for o in outs], 0) for k in outs[0]}
    meta["reps"] = out["mean_est"].shape[0]
    tq = None if meta["truth_q"] is None else np.array(meta["truth_q"])
    i95 = int(np.where(np.isclose(meta["cgrid"], 1.96))[0][0])
    pr = dict(mean_est=out["mean_est"], mean_se=out["mean_se"], pkg_mean=out["pkg_mean"].astype(np.float32))
    if tq is not None and any(meta["q_valid"]):
        lo, hi = out["q_lo"][..., i95], out["q_hi"][..., i95]
        pr["width95"] = (hi - lo).astype(np.float32)
        pr["cover95"] = (lo <= tq[None, None, :]) & (tq[None, None, :] <= hi)
        pr["clip95"] = out["q_clip"]
    np.savez_compressed(os.path.join(RESULTS, "perrep/%s_n%d_N%d_%s.npz") % key[:4], meta=json.dumps(meta), **pr)
    if key[3] in ("mean", "both"):
        M.append(summarize_mean(out, meta))
    if key[3] in ("quant", "both") and any(meta["q_valid"]):
        d = summarize_quant(out, meta); Q.append(d)
pd.concat(M).to_csv(os.path.join(RESULTS, "summary_mean.csv"), index=False)
pd.concat(Q).to_csv(os.path.join(RESULTS, "summary_quant.csv"), index=False)
print(len(groups), "cells aggregated")
