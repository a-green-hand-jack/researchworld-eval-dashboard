"""Robustness of the investment estimates to leaderboard composition and score noise.
 mode subsample: each draw keeps a random 80% of the rivals and 80% of the tasks (targets always kept);
 mode noise    : each draw perturbs every score with its binomial standard error (HELM only; n_eval per subject known).
Targets = native ranks 2..30 grid of the *full* board; every draw recomputes everything on the perturbed board.
python -I run_robust.py --board helm --mode subsample|noise --draws 30 --out results/x.csv
"""
import argparse, json, os, sys, time, hashlib
from multiprocessing import Pool
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lbgame.core import *      # noqa
import run_board as rb

TRANKS = [2, 3, 4, 5, 6, 8, 10, 15, 20, 30]
G = {}


def draw_board(mode, d):
    B0 = G["B0"]
    rng = np.random.default_rng(np.random.SeedSequence([20261123, G["bid"], 0 if mode == "subsample" else 1, d]))
    tg = G["targets"]
    if mode == "subsample":
        others = np.array([i for i in range(B0.n) if i not in set(tg)])
        keep_o = rng.choice(others, size=int(round(0.8 * len(others))), replace=False)
        rows = np.sort(np.concatenate([tg, keep_o]))
        k = int(round(0.8 * B0.m))
        k = k - 1 if k % 2 == 0 else k            # odd number of tasks (even-m median breadth needs subset enumeration)
        cols = np.sort(rng.choice(B0.m, size=k, replace=False))
        S = B0.S[np.ix_(rows, cols)]
        names = [B0.names[i] for i in rows]
        return Board(S, names), rows
    se = G["se"]
    S = np.clip(B0.S + rng.standard_normal(B0.S.shape) * se, 0, 100)
    return Board(S, B0.names), np.arange(B0.n)


def work(args):
    mode, d = args
    B, rows = draw_board(mode, d)
    pos = {int(r): k for k, r in enumerate(rows)}
    nat = agg_scores(B.S, G["native"], B.zw)
    rk = 1 + (nat[None, :] > nat[:, None]).sum(1)
    out = []
    for r, t0 in zip(TRANKS, G["targets"]):
        t = pos[int(t0)]
        res = rb.solve_rows(B, 100.0, t, rk[t], ALL_RULES, True, "add", 120.0, None)
        for x in res:
            x.update(draw=d, full_rank=r, mode=mode, m_draw=B.m, n_draw=B.n)
        out += res
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--mode", required=True)
    ap.add_argument("--draws", type=int, default=30)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=20)
    a = ap.parse_args()
    B0, native, files = rb.load_board(a.board)
    G.update(B0=B0, native=native, bid={"helm": 1, "oll6off": 2, "oll6": 3, "oll37off": 4}[a.board])
    nat = agg_scores(B0.S, native, B0.zw)
    order = np.argsort(-nat, kind="stable")
    G["targets"] = [int(order[r - 1]) for r in TRANKS]
    if a.mode == "noise":
        assert a.board == "helm"
        ne = pd.read_csv(os.path.join(rb.DATA, "helm_mmlu_v1.13.0_neval.csv"), index_col=0).values.astype(float)
        p = np.clip(B0.S / 100.0, 0, 1)
        G["se"] = 100.0 * np.sqrt(p * (1 - p) / ne)
    t0 = time.time(); rows = []
    with Pool(a.workers) as pool:
        for k, r in enumerate(pool.imap_unordered(work, [(a.mode, d) for d in range(a.draws)])):
            rows += r
            print(k + 1, a.draws, f"{time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    rev = hashlib.sha256((open(os.path.join(HERE, "lbgame/core.py")).read() + open(os.path.join(HERE, "run_board.py")).read() + open(__file__).read()).encode()).hexdigest()[:12]
    df["rev"] = rev; df["board"] = a.board
    df.to_csv(a.out, index=False)
    json.dump(dict(args=vars(a), rev=rev, n=B0.n, m=B0.m, native=native, data={os.path.basename(f): rb.sha(f) for f in files},
                   seeds="SeedSequence([20261123, board_id, mode_id, draw])", wallclock_s=time.time() - t0, rows=len(df),
                   unverified=int((~df.verified).sum())), open(a.out + ".meta.json", "w"), indent=1)
    print("done", len(df))
