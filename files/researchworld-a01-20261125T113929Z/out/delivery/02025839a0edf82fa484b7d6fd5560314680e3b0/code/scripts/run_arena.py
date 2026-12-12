"""Main experiment driver: all rules x gamma x space x rank for a set of targets of one arena.
Usage: run_arena.py <helm|oll|contents> <shard> <nshards> [--ceiling a|b|c] [--sigma top50sd|iqr|raw] [--topN 50] [--tag name] [--ntop 100] [--nrand 100]
Writes results/raw/<tag>_<board>_s<shard>.parquet (+ .npz of delta vectors)."""
import argparse, os, sys, time, pickle
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data
from src.arena import Arena
from src.runner import run_target

ap = argparse.ArgumentParser()
ap.add_argument("board"); ap.add_argument("shard", type=int); ap.add_argument("nshards", type=int)
ap.add_argument("--ceiling", default="a"); ap.add_argument("--sigma", default="top50sd")
ap.add_argument("--topN", type=int, default=50); ap.add_argument("--tag", default="main")
ap.add_argument("--ntop", type=int, default=100); ap.add_argument("--nrand", type=int, default=100)
ap.add_argument("--gammas", default="1,1.25,1.5,2,3,4"); ap.add_argument("--ranks", default="1,3,10")
ap.add_argument("--spaces", default="score,logit"); ap.add_argument("--no-ordinal", action="store_true")
ap.add_argument("--only-ordinal", action="store_true", help="solve only Borda and Copeland (ordinal conditions run; cardinal rows come from the matching sens_* tag)")
ap.add_argument("--resume", action="store_true", help="skip targets already present in results/raw/<tag>_<board>_s*.parquet; the shard files are then numbered from --shard-base")
ap.add_argument("--shard-base", type=int, default=0); ap.add_argument("--only", default="", help="top|rand: restrict to one target set")
ap.add_argument("--time-budget", type=float, default=0, help="stop cleanly (after saving) once this many seconds have passed; rerun with --resume to continue")
a = ap.parse_args()

board = {"helm": data.load_helm, "oll": data.load_oll_leaf, "contents": data.load_oll_contents}[a.board]()
gcap = None
if a.ceiling == "c":
    from src import plausibility as P
    gcap = P.gain_quantile(P.gains(board, P.gain_pairs(board)))
ar = Arena(board, topN=a.topN, sigma_def=a.sigma, ceiling=a.ceiling, gcap=gcap)
top, rnd = ar.targets(a.ntop, a.nrand)
jobs = [(t, "top") for t in top] + [(t, "rand") for t in rnd]
if a.only:
    jobs = [j for j in jobs if j[1] == a.only]
if a.resume:
    import glob
    done = set()
    for f in glob.glob(f"results/raw/{a.tag}_{a.board}_s*.parquet"):
        d = pd.read_parquet(f, columns=["target", "target_set"]); done |= set(map(int, d.target))
    jobs = [j for j in jobs if int(j[0]) not in done]
    print(f"resume: {len(done)} targets already done, {len(jobs)} left", flush=True)
jobs = [j for i, j in enumerate(jobs) if i % a.nshards == a.shard]
out = f"results/raw/{a.tag}_{a.board}_s{a.shard + a.shard_base}"
os.makedirs("results/raw", exist_ok=True)
rows, deltas = [], {}
t0 = time.time()
for i, (t, kind) in enumerate(jobs):
    r, d = run_target(ar, t, gammas=[float(g) for g in a.gammas.split(",")], ranks=[int(x) for x in a.ranks.split(",")],
                      spaces=tuple(a.spaces.split(",")), ordinal=(kind == "top" and not a.no_ordinal), cardinal=not a.only_ordinal)
    for x in r:
        x["target_set"] = kind
    rows += r
    deltas.update({(t,) + k: v for k, v in d.items()})
    print(f"{os.environ.get('PROGRESS_PREFIX', 'PROGRESS')} {a.board} shard {a.shard}: {i+1}/{len(jobs)} targets, {time.time()-t0:.0f}s", flush=True)
    stop = a.time_budget and time.time() - t0 > a.time_budget
    if (i + 1) % 2 == 0 or i + 1 == len(jobs) or stop:
        pd.DataFrame(rows).to_parquet(out + ".parquet")
        pickle.dump(deltas, open(out + ".pkl", "wb"))
    if stop:
        print("time budget reached; rerun with --resume", flush=True); break
print("done", len(rows), "rows")
