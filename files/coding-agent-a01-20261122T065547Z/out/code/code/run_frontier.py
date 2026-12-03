"""Breadth/depth frontier k*(g) on a dense grid of per-task gain budgets g, for a few targets.
python -I run_frontier.py --board helm --ranks 2,5,10,20 --out results/frontier_helm.csv"""
import argparse, json, os, sys, time, hashlib
from multiprocessing import Pool
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lbgame.core import *      # noqa
import run_board as rb

GS = [0.25, 0.5, 1, 1.5, 2, 3, 4, 5, 7.5, 10, 15, 20, 30, 50, 100]
G = {}

def work(args):
    t, rule, rank = args
    B = G["B"]; out = []
    for g in GS:
        r = solve(B, t, rule, 100.0, "count", float(g), time_limit=120.0) if rule in ORDINAL else solve(B, t, rule, 100.0, "count", float(g))
        out.append(dict(board=G["name"], target=B.names[t], native_rank=rank, rule=rule, g=g, k=r["value"], first0=r["first0"],
                        status=r.get("status", "closed_form")))
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True); ap.add_argument("--ranks", default="2,5,10,20")
    ap.add_argument("--out", required=True); ap.add_argument("--workers", type=int, default=20)
    a = ap.parse_args()
    B, native, files = rb.load_board(a.board)
    G.update(B=B, name=a.board)
    order = np.argsort(-agg_scores(B.S, native, B.zw), kind="stable")
    ranks = [int(x) for x in a.ranks.split(",")]
    jobs = [(int(order[r - 1]), rule, r) for r in ranks for rule in ALL_RULES]
    t0 = time.time(); rows = []
    with Pool(a.workers) as pool:
        for r in pool.imap_unordered(work, jobs):
            rows += r
    df = pd.DataFrame(rows)
    rev = hashlib.sha256((open(os.path.join(HERE, "lbgame/core.py")).read() + open(__file__).read()).encode()).hexdigest()[:12]
    df["rev"] = rev
    df.to_csv(a.out, index=False)
    json.dump(dict(args=vars(a), rev=rev, n=B.n, m=B.m, native=native, data={os.path.basename(f): rb.sha(f) for f in files},
                   wallclock_s=time.time() - t0, rows=len(df)), open(a.out + ".meta.json", "w"), indent=1)
    print("done", len(df), time.time() - t0)
