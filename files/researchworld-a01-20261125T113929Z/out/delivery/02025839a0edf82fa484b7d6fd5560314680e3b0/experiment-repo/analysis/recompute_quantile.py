"""Re-solve and re-verify rows with verified=False (tie-at-threshold quantile cases, see PREREG.md log) using the fixed verifier.
Usage: recompute_quantile.py <tag> [board]   (all shards of that tag, or only those of one board key oll|helm|contents; rewrites the parquet in place, original kept as .orig)"""
import glob, shutil, sys, os
import numpy as np, pandas as pd
from common import *
from src import solvers as V
from src.arena import Arena, breadth
from src.runner import solve_rule

tag = sys.argv[1]
only = sys.argv[2] if len(sys.argv) > 2 else "*"
for f in sorted(glob.glob(f"{ROOT}/results/raw/{tag}_{only}_s*.parquet")):
    d = pd.read_parquet(f)
    bad = d.index[(~d.verified.astype(bool)) & d.feasible.astype(bool)]
    if len(bad) == 0:
        continue
    bn = d.board.iloc[0]
    key = BOARD_KEY[bn]
    shutil.copy(f, f + ".orig")
    fixed = 0
    for i in bad:
        r = d.loc[i]
        ar = arena(key, topN=int(r.topN), sigma_def=r.sigma_def, ceiling=r.ceiling)
        inst = ar.inst(int(r.target), float(r.gamma), r.space, int(r.r))
        rule = ar.rules[r.rule]
        res = solve_rule(ar, inst, r.rule, rule)
        ok, rk = V.verify(inst, rule, res)
        d.loc[i, ["cost", "verified", "rank_after"]] = [res["cost"], bool(ok), rk]
        fixed += ok
    d.to_parquet(f)
    print(os.path.basename(f), "rows re-solved", len(bad), "now verified", int(fixed))
