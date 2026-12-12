#!/usr/bin/env python3
"""ADAPT (exploratory): a source-only choice among SRS_DIFF, SADE and BESTK, per (partition, k).

Nested, as specified in Brief rev. 9: the outer folds are the family-grouped source folds of the grid run (the single
'top-20% of the sources' fold on the extrapolation split; same seed, hence the same folds).  Inside the training part of
each outer fold every candidate redoes ALL of its tuning (hyper-parameter grid and, for the difference estimators, the
weight w) by inner family-grouped CV on that training part (extrapolation: inner top-20% fold), is then fitted on the whole
training part and applied to the held-out source models; the pooled squared error of the full-score prediction there is the
candidate's choice score.  ADAPT picks the smallest score; ties go to SRS_DIFF.  Nothing of the targets enters.

The chosen candidate's predictions are those of the grid run (refit on all sources, tuned as when run alone), so only the
choice is computed here.  Output: <out>/<bench>/<split>_S<S>_p<i>.npz with ks, cands, score (nk, 3), choice (nk,).
usage: adapt_choice.py --bench bbh --cells interp:all:0-19 extrap:all:0-19 interp:30:0-9 ...
"""
import argparse, os, sys, time, json
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import data, methods as M
from bpred.runner import make_folds, draw_rngs, _seed, METHODS, KS

CANDS = ("SRS_DIFF", "SADE", "BESTK")        # tie order = list order (SRS_DIFF first)


def tune_pick(reg, Xtr, inner_ctxs, k, seed_tag, R_t):
    """(grid index, variant) with the smallest inner-CV error; same rule as the grid run."""
    scores = {}
    for gi, hp in enumerate(reg["grid"]):
        acc_err = {}
        for fi, (fc, Xv) in enumerate(inner_ctxs):
            tv = Xv.mean(1)
            rr = draw_rngs(_seed(*seed_tag, k, "in", fi), R_t)
            res = reg["fn"](fc, Xv, k, hp, rr, R_t)
            for var, pr in res.items():
                if isinstance(var, tuple) and var[0] == "var":
                    continue
                acc_err.setdefault(var, []).append(((pr - tv[None, :]) ** 2).mean() * len(Xv))
        nv = sum(len(Xv) for _, Xv in inner_ctxs)
        for var, lst in acc_err.items():
            scores[(gi, var)] = sum(lst) / nv
    if not scores:
        return 0, None
    (gi, var), _ = min(scores.items(), key=lambda kv: (kv[1], kv[0][0]))
    return gi, var


def run_partition(bench, split, S, part, out_path, d, ks=KS, R_t=4, seed0=20260, epochs=25):
    t0 = time.time()
    X, fam = d["X"], d["fam"]
    acc = X.mean(1)
    rng = np.random.default_rng(_seed(seed0, bench, split, part))
    if split == "extrap":
        src, tgt = data.split_extrap(fam, acc, rng)
    else:
        src, tgt = data.split_interp(fam, acc, rng, blocked=(split == "interp"))
    src = data.subsample_sources(src, fam, S, rng)
    N = X.shape[1]
    Xs, fs = X[src], fam[src]
    frng = np.random.default_rng(_seed(seed0, bench, split, S, part, "folds"))
    outer = make_folds(src, fs, Xs.mean(1), split, frng)
    tag = (seed0, bench, split, S, part, "adapt")
    kk = [k for k in ks if k <= N // 4]
    sq = np.zeros((len(kk), len(CANDS)))
    nval = 0
    for oj, (tr, val) in enumerate(outer):
        Xtr, ftr = Xs[tr], fs[tr]
        ctx = M.Ctx(Xtr, ftr, seed=_seed(*tag, oj, "ctx") % 1000, epochs=epochs)
        irng = np.random.default_rng(_seed(*tag, oj, "innerfolds"))
        inner = make_folds(np.arange(len(tr)), ftr, Xtr.mean(1), split, irng)
        ictx = [(M.Ctx(Xtr[a], ftr[a], seed=ctx.seed + 1 + i, epochs=epochs), Xtr[b]) for i, (a, b) in enumerate(inner)]
        Xv = Xs[val]
        tv = Xv.mean(1)
        nval += len(val)
        for ik, k in enumerate(kk):
            for ic, c in enumerate(CANDS):
                reg = M.REG[METHODS[c][0]]
                R = R_t if reg["stoch"] else 1
                if ictx:
                    gi, var = tune_pick(reg, Xtr, ictx, k, tag + (oj, c), R)
                else:
                    gi, var = 0, None
                hp = reg["grid"][gi]
                rr = draw_rngs(_seed(*tag, oj, c, k, "out"), R)
                res = reg["fn"](ctx, Xv, k, hp, rr, R)
                if var not in res:
                    var = [v for v in res if not (isinstance(v, tuple) and v[0] == "var")][0]
                sq[ik, ic] += ((res[var] - tv[None, :]) ** 2).mean() * len(val)
    score = sq / max(nval, 1)
    choice = np.array([min(range(len(CANDS)), key=lambda c: (score[i, c], c)) for i in range(len(kk))])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    np.savez_compressed(out_path, ks=np.array(kk), cands=np.array(CANDS), score=score, choice=choice,
                        n_outer=len(outer), n_val=nval, n_src=len(src),
                        meta=json.dumps(dict(bench=bench, split=split, S_req=S, part=part, R_tune=R_t, wall=time.time() - t0)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--cells", nargs="+", required=True, help="split:S:lo-hi")
    ap.add_argument("--out", default="/hutian/results_adapt")
    a = ap.parse_args()
    d = data.load(a.bench)
    t0 = time.time()
    for spec in a.cells:
        split, S, r = spec.split(":")
        lo, hi = map(int, r.split("-"))
        for part in range(lo, hi + 1):
            path = os.path.join(a.out, a.bench, f"{split}_S{S}_p{part}.npz")
            if os.path.exists(path):
                continue
            run_partition(a.bench, split, None if S == "all" else int(S), part, path + ".tmp.npz", d)
            os.replace(path + ".tmp.npz", path)
            print(f"HUTIAN_PROGRESS adapt {a.bench} {spec} p={part} elapsed {time.time()-t0:.0f}s", flush=True)
