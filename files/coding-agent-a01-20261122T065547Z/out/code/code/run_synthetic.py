"""Synthetic factor-model boards: how required investment depends on #tasks m and task correlation rho.
SIMULATION (not leaderboard evidence).  s_ij = clip(50 + 15*(sqrt(rho)*a_i + sqrt(1-rho)*e_ij), 0, 100).
python -I run_synthetic.py --out results/synthetic.csv [--reps 100] [--workers 20]
"""
import argparse, json, os, sys, time, hashlib
from multiprocessing import Pool
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lbgame.core import *      # noqa
import run_board as rb

N_MODELS = 80
MS = [5, 11, 23, 47]
RHOS = [0.0, 0.25, 0.5, 0.75, 0.9]
TARGET_RANKS = [2, 10]


def make_board(m, rho, rep):
    ss = np.random.SeedSequence([20261122, m, int(round(rho * 100)), rep])
    rng = np.random.default_rng(ss)
    a = rng.standard_normal(N_MODELS)
    e = rng.standard_normal((N_MODELS, m))
    S = np.clip(50 + 15 * (np.sqrt(rho) * a[:, None] + np.sqrt(1 - rho) * e), 0, 100)
    return Board(S)


def work(args):
    m, rho, rep = args
    B = make_board(m, rho, rep)
    mean = agg_scores(B.S, "mean")
    order = np.argsort(-mean, kind="stable")
    rows = []
    for r in TARGET_RANKS:
        t = int(order[r - 1])
        res = rb.solve_rows(B, 100.0, t, r, ALL_RULES, True, "add", 120.0, None)
        for x in res:
            x.update(m=m, rho=rho, rep=rep, tgt_rank=r)
        rows += res
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--workers", type=int, default=20)
    a = ap.parse_args()
    jobs = [(m, rho, rep) for m in MS for rho in RHOS for rep in range(a.reps)]
    t0 = time.time(); rows = []
    with Pool(a.workers) as pool:
        for k, r in enumerate(pool.imap_unordered(work, jobs, chunksize=2)):
            rows += r
            if k % 100 == 0:
                print(k, len(jobs), f"{time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    rev = hashlib.sha256((open(os.path.join(HERE, "lbgame/core.py")).read() + open(os.path.join(HERE, "run_board.py")).read() + open(__file__).read()).encode()).hexdigest()[:12]
    df["rev"] = rev
    df.to_csv(a.out, index=False)
    json.dump(dict(args=vars(a), rev=rev, n_models=N_MODELS, ms=MS, rhos=RHOS, target_ranks=TARGET_RANKS,
                   seeds="SeedSequence([20261122, m, round(100*rho), rep])", wallclock_s=time.time() - t0,
                   rows=len(df), unverified=int((~df.verified).sum())), open(a.out + ".meta.json", "w"), indent=1)
    print("done", len(df), time.time() - t0)
