"""C3: do reported scores corrupt comparisons?  Per-replicate records of reported vs true difference for
 (i) tuned (best of K on S) vs an untuned reference configuration of a given quality rank,
 (ii) same tuner (random search) with a large (K_A) vs small (K_B, a subset) budget,
 (iii) two tuners (random search vs successive halving) over the same pool.
Reports: naive (both arms on S), R3 (selection-bootstrap corrected arms), CF (closed-form corrected arms), split
(search on 0.8N, difference on a fresh reserve of 0.2N).  Truth = paired difference on the pool items outside S/M.
(iv) exact-null control: random search over two disjoint random halves of the pool (E true difference = 0);
pair 1 with the pool's best configuration as reference is the positive control (the tuned arm cannot truly beat it).
usage: run_decisions.py MATRIX.npz SPLIT OUT.parquet [REPS] [PROCS] [SHARD i/m]"""
import sys, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from pools import *
from data import load_split, shard_tasks

NS = [50, 100, 200]
Y = None
COLS = None
SPLIT = None
BOOT = 100


def init(path, split):
    global Y, COLS, SPLIT
    SPLIT = split
    Y, COLS = load_split(path, split)


def arm(YS, kind, rng):
    """Search + corrections for one arm.  kind: 'random', 'sh', or ('ref', idx) for a fixed configuration."""
    if isinstance(kind, tuple):
        c = kind[1]
        return dict(c=c, x=float(YS[:, c].mean()), o=0.0, g=0.0)
    c = SEARCH[kind](YS, rng)
    o = optimism_boot(YS, SEARCH[kind], BOOT, rng)
    g = log_predictor(YS, BOOT, rng)["G_pred"]
    return dict(c=c, x=float(YS[:, c].mean()), o=o, g=g)


def record(Ysub_all, A, B, N, rng, extra):
    """One replicate; A, B are arm kinds over column index sets given as (kind, columns)."""
    P = Ysub_all.shape[0]
    perm = rng.permutation(P)
    m = int(round(N / 5))
    S, M, T = perm[:N - m], perm[N - m:N], perm[N:]
    SF = perm[:N]
    rec = dict(extra)
    rec["K_A"], rec["K_B"] = len(A[1]), len(B[1])
    # --- full-budget arms searched on all N items
    arms = []
    for kind, cols in (A, B):
        a = arm(Ysub_all[SF][:, cols], kind, rng); a["col"] = cols[a["c"]]; arms.append(a)
    a, b = arms
    diff_item = Ysub_all[SF][:, a["col"]].astype(float) - Ysub_all[SF][:, b["col"]]
    se = max(diff_item.std(ddof=1) / np.sqrt(N), 1e-3)
    YT = Ysub_all[T]
    rec["d_true"] = float(YT[:, a["col"]].mean() - YT[:, b["col"]].mean())
    rec["same_choice"] = int(a["col"] == b["col"])
    for name, da, db in (("naive", 0, 0), ("R3", a["o"], b["o"]), ("CF", a["g"], b["g"])):
        dh = (a["x"] - da) - (b["x"] - db)
        rec[f"dhat_{name}"] = dh; rec[f"lb_{name}"] = dh - Z95 * se
    # --- split: search on N-m items, compare on the reserve
    arms2 = []
    for kind, cols in (A, B):
        a2 = arm_plain(Ysub_all[S][:, cols], kind, rng); a2["col"] = cols[a2["c"]]; arms2.append(a2)
    a2, b2 = arms2
    dm = Ysub_all[M][:, a2["col"]].astype(float) - Ysub_all[M][:, b2["col"]]
    dh = dm.mean(); se2 = max(dm.std(ddof=1) / np.sqrt(m), 1e-3)
    rec["dhat_split"] = float(dh); rec["lb_split"] = float(dh - Z95 * se2)
    rec["d_true_split"] = float(YT[:, a2["col"]].mean() - YT[:, b2["col"]].mean())
    return rec


def arm_plain(YS, kind, rng):
    if isinstance(kind, tuple):
        return dict(c=kind[1])
    return dict(c=SEARCH[kind](YS, rng))


def cell(args):
    pair, regime, pid, idx, N, reps, seed, extra = args
    rng = np.random.default_rng(np.random.SeedSequence([seed, pair, len(idx), int(idx.sum()), N, extra.get("ref_rank", 0), extra.get("K_B", 0)]))
    recs = []
    for r in range(reps):
        if pair == 1:    # tuned vs reference
            ref = extra["ref"]
            cols = np.array([c for c in idx if c != ref])
            A = ("random", cols); B = (("ref", 0), np.array([ref]))
        elif pair == 2:  # K_A vs K_B (subset)
            sub = np.sort(rng.choice(idx, extra["K_B"], replace=False))
            A = ("random", idx); B = ("random", sub)
        elif pair == 4:  # exact-null control: random search on two disjoint random halves of the pool
            perm = rng.permutation(idx)
            h = len(idx) // 2
            A = ("random", np.sort(perm[:h])); B = ("random", np.sort(perm[h:2 * h]))
        else:            # random vs SH
            A = ("random", idx); B = ("sh", idx)
        rec = record(Y, A, B, N, rng, dict(split=SPLIT, synthetic=0, pair=pair, regime=regime, pool=f"K{len(idx)}-{regime}{pid}", K=len(idx), N=N, full_grid=int(len(idx) == Y.shape[1]), cfg_idx=" ".join(str(COLS[i]) for i in idx), **{k: v for k, v in extra.items() if k != "ref"}))
        recs.append(rec)
    return recs


if __name__ == "__main__":
    path, split, out = sys.argv[1], sys.argv[2], sys.argv[3]
    reps = int(sys.argv[4]) if len(sys.argv) > 4 else 500
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    init(path, split)
    tasks = []
    for K in [5, 10, 20, 40]:
        if K > Y.shape[1]: continue
        for regime, pid, idx in make_pools(Y, K, n_random=3, n_mixed=2, n_strong=1)[:8]:
            for N in NS:
                inpool = idx[np.argsort(-Y[:, idx].mean(0))]       # pool members, best first
                for rank in [r for r in (1, 4, 8) if r <= max(K // 2, 1)]:
                    ref = int(inpool[rank - 1])      # reference = the pool's rank-th best configuration (on all pool items)
                    tasks.append((1, regime, pid, idx, N, reps, 0, dict(ref=ref, ref_rank=rank, K_B=1)))
                tasks.append((3, regime, pid, idx, N, reps, 0, dict(K_B=len(idx))))
                if K >= 10:
                    tasks.append((4, regime, pid, idx, N, reps, 0, dict(K_B=K // 2)))
                if K >= 10:
                    for KB in sorted({max(2, K // 2), max(2, K // 4), max(2, K // 8)}):
                        tasks.append((2, regime, pid, idx, N, reps, 0, dict(K_B=KB)))
    tasks = shard_tasks(tasks, sys.argv[6] if len(sys.argv) > 6 else "")
    print(len(tasks), "cells", flush=True)
    res = []
    with Pool(procs, initializer=init, initargs=(path, split)) as P:
        for i, r in enumerate(P.imap_unordered(cell, tasks)):
            res += r
            if i % 20 == 0:
                print(i, flush=True)
    pd.DataFrame(res).to_parquet(out)
    print("done", len(res))
