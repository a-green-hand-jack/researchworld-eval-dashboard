"""Crowded-top sensitivity (OLL): rerun the rank-1 attacks on sub-leaderboards that remove near-duplicates:
all | no_merge (drop 'Merged' models) | no_merge_ft (also drop fine-tuned/chat/merge types: keep pretrained, continuously pretrained) .
Usage: run_crowded.py <subset> [ntop]. Results: results/raw/crowd_<subset>_oll_s0.parquet"""
import os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data
from src.arena import Arena
from src.runner import run_target

sub = sys.argv[1]; ntop = int(sys.argv[2]) if len(sys.argv) > 2 else 30
b2 = data.load_oll_subset(sub)
idx = range(len(b2.models))
ar = Arena(b2)
rows = []
t0 = time.time()
for i, t in enumerate(ar.order[:ntop]):
    r, _ = run_target(ar, int(t), gammas=[1.0, 2.0, 4.0], ranks=[1], spaces=("score",), ordinal=False)
    for x in r:
        x["subset"] = sub; x["target_set"] = "top"; x["M"] = len(idx)
    rows += r
    print(f"{os.environ.get('PROGRESS_PREFIX', 'PROGRESS')} crowd {sub}: {i+1}/{ntop} {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_parquet(f"results/raw/crowd_{sub}_oll_s0.parquet")
