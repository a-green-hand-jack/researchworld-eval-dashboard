#!/usr/bin/env python3
"""Leakage positive control and audit for BESTK (best-k items from sources + ridge).

For the same partitions as the grid (split `interp`, S=all) it fits BESTK twice with identical code and a fixed ridge
lambda: (clean) on the source models only, as in the grid; (leaky) on sources + the target models, i.e. the selection
and the ridge map see the targets' full scores.  The clean fit must reproduce the grid's BESTK error order of
magnitude; the leaky fit shows how much a leak would be worth.  It also checks that the selected subset has k distinct
items and is the same for every target of a partition, and reports ESS ratio with the truncation at N/k.

usage: leak_check.py [--benches gpqa bbh mmlu ...] [--parts 10] [--k 10 50] [--out results/tidy/leak_check.csv]
"""
import argparse, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import data, methods as M, runner


def fit_predict(Xsrc, Xtgt, k, lam):
    ctx = M.Ctx(Xsrc, np.zeros(len(Xsrc), int), seed=0)
    idx = M._omp_select(ctx, k)
    assert len(set(idx.tolist())) == k
    Xs = ctx.X[:, idx]
    mu = Xs.mean(0)
    Xc = Xs - mu
    w = np.linalg.solve(Xc.T @ Xc + lam * np.eye(k), Xc.T @ (ctx.acc - ctx.acc.mean()))
    return M._clip01(ctx.acc.mean() + (Xtgt[:, idx] - mu) @ w), idx


def ess_ratio(err, truth, N, k):
    s2 = N / (N - 1) * truth * (1 - truth)
    mse, s2m = (err ** 2).mean(), s2.mean()
    return min(N * s2m / (N * mse + s2m) / k, N / k)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benches", nargs="*", default=["gpqa", "bbh", "mmlu", "arc_challenge", "legalbench"])
    ap.add_argument("--parts", type=int, default=10)
    ap.add_argument("--k", type=int, nargs="*", default=[10, 50])
    ap.add_argument("--lam", type=float, default=10.0)
    ap.add_argument("--seed0", type=int, default=20260)
    ap.add_argument("--out", default="results/tidy/leak_check.csv")
    a = ap.parse_args()
    rows = []
    for b in a.benches:
        d = data.load(b)
        X, fam = d["X"], d["fam"]
        acc = X.mean(1)
        N = X.shape[1]
        for k in a.k:
            res = {"clean": [], "leaky": []}
            for part in range(a.parts):
                rng = np.random.default_rng(runner._seed(a.seed0, b, "interp", part))
                src, tgt = data.split_interp(fam, acc, rng, blocked=True)
                src = data.subsample_sources(src, fam, None, rng)
                assert not (set(fam[src]) & set(fam[tgt]))
                truth = X[tgt].mean(1)
                p, idx = fit_predict(X[src].astype(float), X[tgt], k, a.lam)
                res["clean"].append((p - truth, truth))
                p2, _ = fit_predict(X[np.concatenate([src, tgt])].astype(float), X[tgt], k, a.lam)
                res["leaky"].append((p2 - truth, truth))
            for v, lst in res.items():
                e = np.concatenate([x[0] for x in lst]); t = np.concatenate([x[1] for x in lst])
                rows.append(dict(benchmark=b, k=k, variant=v, lam=a.lam, n_parts=a.parts, n_targets=len(e), N=N,
                                 MAE=float(np.abs(e).mean()), RMSE=float(np.sqrt((e ** 2).mean())), ess_ratio=ess_ratio(e, t, N, k),
                                 ess_cap=N / k))
            print(b, k, [(r["variant"], round(r["MAE"], 4), round(r["ess_ratio"], 2)) for r in rows[-2:]], flush=True)
    pd.DataFrame(rows).to_csv(a.out, index=False)


if __name__ == "__main__":
    main()
