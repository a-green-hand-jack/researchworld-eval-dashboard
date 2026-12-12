"""Pickle the vote tables (small) so that jobs on machines without /hutian/data can run.  Usage: make_votes_cache.py OUTDIR"""
import os, pickle, sys
from fliplib import registry
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for name in ["arena55k", "arena140k", "mt_human", "mt_gpt4", "nba"]:
    v = registry._base(name)
    with open(f"{out}/{name}.pkl", "wb") as f:
        pickle.dump(v, f, protocol=4)
    print(name, os.path.getsize(f"{out}/{name}.pkl") / 1e6, "MB")
