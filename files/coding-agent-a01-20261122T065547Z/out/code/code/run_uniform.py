"""Baseline without targeting: raise *all* tasks by the same d points (capped at the ceilings) -- the smallest d that makes t strictly first.
cost_uniform = sum_j min(d, c_j - s_tj).  python -I run_uniform.py --board helm --out results/uniform_helm.csv [--targets all|grid]"""
import argparse, json, os, sys, time, hashlib
from multiprocessing import Pool
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lbgame.core import *      # noqa
import run_board as rb
G = {}

def uniform(B, t, rule):
    s = B.S[t]; h = 100.0 - s
    def win(d):
        return first_strict(B, t, s + np.minimum(d, h), rule)
    a = agg_scores(B.S, rule, B.zw)
    if a[t] > np.max(np.delete(a, t)):
        return 0.0, 0.0
    if not win(100.0):
        return np.inf, np.inf
    lo, hi = 0.0, 100.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if win(mid):
            hi = mid
        else:
            lo = mid
    return hi, float(np.sum(np.minimum(hi, h)))

def work(t):
    B = G["B"]; out = []
    for rule in ALL_RULES:
        d, c = uniform(B, t, rule)
        out.append(dict(target=B.names[t], tidx=t, native_rank=int(G["rank"][t]), rule=rule, d_uniform=d, cost_uniform=c))
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--targets", default="all"); ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    B, native, files = rb.load_board(a.board)
    nat = agg_scores(B.S, native, B.zw); order = np.argsort(-nat, kind="stable")
    rank = np.empty(B.n, int); rank[order] = np.arange(1, B.n + 1)
    G.update(B=B, rank=rank)
    if a.targets == "grid":
        ts = [int(order[r - 1]) for r in rb.GRID if r <= B.n]
    elif a.targets == "head":
        ts = [int(i) for i in order[:300]]
    else:
        ts = [int(i) for i in order]
    t0 = time.time()
    if a.board in ("oll6", "oll37"):
        _ = B.cnt
    rows = []
    with Pool(a.workers) as pool:
        for r in pool.imap_unordered(work, ts, chunksize=4):
            rows += r
    df = pd.DataFrame(rows)
    rev = hashlib.sha256((open(os.path.join(HERE, "lbgame/core.py")).read() + open(__file__).read()).encode()).hexdigest()[:12]
    df["rev"] = rev; df["board"] = a.board
    df.to_csv(a.out, index=False)
    json.dump(dict(args=vars(a), rev=rev, n=B.n, m=B.m, data={os.path.basename(f): rb.sha(f) for f in files},
                   wallclock_s=time.time() - t0, rows=len(df)), open(a.out + ".meta.json", "w"), indent=1)
    print("done", len(df), time.time() - t0)
