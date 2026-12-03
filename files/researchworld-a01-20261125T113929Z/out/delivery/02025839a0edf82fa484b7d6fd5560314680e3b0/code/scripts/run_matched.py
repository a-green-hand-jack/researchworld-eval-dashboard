"""Matched-rank control (post hoc, see PREREG.md): for each rule A, the targets are the models ranked 2..k by A's own ranking of all M models
(rank under A = 1 + #{others with aggregate >= own}, ties against the model; rank-1 models excluded since their cost is 0), and only the rule A is
priced on them: I*_1 of A for gamma in --gammas, both spaces (the ranking is always by the rule on the scores; logit only changes the cost metric).
Usage: run_matched.py <helm|oll> <shard> <nshards> [--k 100] [--gammas 1,2,4] [--tag matched] [--no-ordinal]
Writes results/raw/<tag>_<board>_s<shard>.parquet (+ .pkl of delta vectors); extra columns sel_rule, init_rank, agg_gap (leader's aggregate minus the target's,
in the rule's own units; Borda/Copeland: points)."""
import argparse, os, sys, time, pickle
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data
from src.arena import Arena
from src.runner import run_target

ap = argparse.ArgumentParser()
ap.add_argument("board"); ap.add_argument("shard", type=int); ap.add_argument("nshards", type=int)
ap.add_argument("--k", type=int, default=100); ap.add_argument("--gammas", default="1,2,4"); ap.add_argument("--tag", default="matched")
ap.add_argument("--no-ordinal", action="store_true"); ap.add_argument("--only", default="", help="comma list of rules to run (default all)")
ap.add_argument("--resume", action="store_true"); ap.add_argument("--shard-base", type=int, default=0)
a = ap.parse_args()

board = {"helm": data.load_helm, "oll": data.load_oll_leaf}[a.board]()
ar = Arena(board)
names = [n for n in ar.rules if not (a.no_ordinal and n in ("borda", "copeland"))]
if a.only:
    names = [n for n in names if n in a.only.split(",")]
jobs = []
for name in names:
    agg = np.asarray(ar.agg(ar.rules[name]), float)
    order = np.argsort(-agg, kind="stable")[:a.k]
    srt = np.sort(agg)
    for t in order:
        rk = 1 + int(np.sum(agg >= agg[t])) - 1                      # others with aggregate >= own, plus one
        if rk < 2:
            continue
        lead = float(np.max(np.delete(agg, t)))
        jobs.append((name, int(t), rk, lead - float(agg[t])))
done = set()
if a.resume:
    import glob
    for f in glob.glob(f"results/raw/{a.tag}_{a.board}_s*.parquet"):
        d = pd.read_parquet(f, columns=["target", "sel_rule"]); done |= set(zip(d.sel_rule, map(int, d.target)))
    jobs = [j for j in jobs if (j[0], j[1]) not in done]
    print(f"resume: {len(done)} done, {len(jobs)} left", flush=True)
jobs = [j for i, j in enumerate(jobs) if i % a.nshards == a.shard]
out = f"results/raw/{a.tag}_{a.board}_s{a.shard + a.shard_base}"
rows, deltas = [], {}
t0 = time.time()
for i, (name, t, rk, gap) in enumerate(jobs):
    r, d = run_target(ar, t, gammas=[float(g) for g in a.gammas.split(",")], ranks=[1], only_rules=[name], ordinal=True, cardinal=True)
    for x in r:
        x.update(target_set="matched", sel_rule=name, init_rank=rk, agg_gap=gap)
    rows += r
    deltas.update({(t,) + k: v for k, v in d.items()})
    print(f"PROGRESS matched {a.board} shard {a.shard}: {i+1}/{len(jobs)} (rule, target) pairs, {time.time()-t0:.0f}s", flush=True)
    if (i + 1) % 10 == 0 or i + 1 == len(jobs):
        pd.DataFrame(rows).to_parquet(out + ".parquet"); pickle.dump(deltas, open(out + ".pkl", "wb"))
print("done", len(rows), "rows")
