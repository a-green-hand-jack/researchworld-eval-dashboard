#!/usr/bin/env python3
"""ADAPT-4 (exploratory, Brief rev. 12 F2): the nested source-only choice of adapt_choice.py with SRS added to the candidates
{SRS, SRS_DIFF, SADE, BESTK}; ties go to SRS, then SRS_DIFF (tie order = list order).

The three non-SRS candidate scores are those already computed by adapt_choice.py (same outer folds, same inner grouped 4-fold
tuning; `--adapt3` directory), so ADAPT-4 differs from ADAPT only through the SRS candidate.  SRS has nothing to tune; its choice
score on the held-out source models of an outer fold is the *exact expected* squared error of the mean of k items drawn without
replacement, (1 - k/N) s^2 / k with s^2 = sum_i (x_i - mean)^2 / (N - 1), pooled over the held-out models like the other scores
(it is noise-free, whereas the other scores average 4 random draws; this makes SRS slightly less noisy, not better on average).
The chosen candidate's predictions are those of the grid run, as for ADAPT.  Nothing of the targets enters.
Output: <out>/<bench>/<split>_S<S>_p<i>.npz with ks, cands, score (nk, 4), choice (nk,).
usage: adapt4_choice.py --bench bbh --cells interp:all:0-19 ...
"""
import argparse, os, sys, json
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import data
from bpred.runner import make_folds, _seed

CANDS = ("SRS", "SRS_DIFF", "SADE", "BESTK")


def run_partition(bench, split, S, part, d, z3, seed0=20260):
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
    ks = [int(k) for k in z3["ks"]]
    s2 = Xs.var(1, ddof=1)
    sq = np.zeros(len(ks))
    nval = 0
    for tr, val in outer:
        nval += len(val)
        for ik, k in enumerate(ks):
            sq[ik] += ((1 - k / N) * s2[val] / k).sum()
    assert nval == int(z3["n_val"]), (nval, int(z3["n_val"]))
    srs = sq / nval
    score = np.column_stack([srs, z3["score"]])
    choice = np.array([min(range(4), key=lambda c: (score[i, c], c)) for i in range(len(ks))])
    return ks, score, choice, z3


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--cells", nargs="+", required=True, help="split:S:lo-hi")
    ap.add_argument("--adapt3", default="/hutian/results_adapt")
    ap.add_argument("--out", default="/hutian/results_adapt4")
    a = ap.parse_args()
    d = data.load(a.bench)
    for spec in a.cells:
        split, S, r = spec.split(":")
        lo, hi = map(int, r.split("-"))
        for part in range(lo, hi + 1):
            f3 = os.path.join(a.adapt3, a.bench, f"{split}_S{S}_p{part}.npz")
            if not os.path.exists(f3):
                continue
            z3 = np.load(f3, allow_pickle=True)
            ks, score, choice, _ = run_partition(a.bench, split, None if S == "all" else int(S), part, d, z3)
            path = os.path.join(a.out, a.bench, f"{split}_S{S}_p{part}.npz")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            np.savez_compressed(path, ks=np.array(ks), cands=np.array(CANDS), score=score, choice=choice, n_val=int(z3["n_val"]),
                                n_src=int(z3["n_src"]), meta=json.dumps(dict(bench=a.bench, split=split, S_req=S, part=part)))
