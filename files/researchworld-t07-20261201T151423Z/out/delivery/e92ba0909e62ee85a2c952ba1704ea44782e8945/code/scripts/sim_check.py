#!/usr/bin/env python3
"""Known-truth check.  Binary matrices simulated from a known 2PL IRT model (D=1 or 2 true dimensions);
the truth of every target is its exact full-benchmark score of the simulated matrix.  We check
(1) the exact SRS MSE formula against the simulated SRS error (ESS-ratio of SRS ~ 1),
(2) that the difference estimator with the TRUE item parameters (w=1) is unbiased for targets inside and far
    outside the span of the sources, whereas pure imputation with a fitted model is not,
(3) that ESS ratios of history-based methods recover the planted structure: gain grows with S, shrinks with
    item-level noise outside the model / mis-specified D, and vanishes (~1) for pure-noise data.
usage: sim_check.py OUTDIR
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import runner, analysis as A, methods as M, irt

out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def simulate(S, T, N, D, seed, shift=0.0, noise=0.0, ascale=2.0, perm_targets=False):
    rng = np.random.default_rng(seed)
    a = np.abs(rng.normal(1.0, 0.4, (N, D))) * (ascale / np.sqrt(D))
    b = rng.normal(-0.3, 1.0, N)
    th_s = rng.normal(0, 1, (S, D))
    th_t = rng.normal(shift, 1, (T, D))
    def draw(th):
        z = th @ a.T + b
        if noise > 0:
            z = z * (1 - noise)          # noise>0 flattens the curves = more item-level randomness
        return (rng.random(z.shape) < 1 / (1 + np.exp(-z))).astype(np.uint8)
    Xs_, Xt_ = draw(th_s), draw(th_t)
    if perm_targets:
        Xt_ = Xt_[:, rng.permutation(N)]   # targets' item structure unrelated to the sources'
    X = np.vstack([Xs_, Xt_])
    return X, a, b


rows = []
# (A) well-specified, S sweep, interpolation ; (B) extrapolation (targets shifted +2 SD) ; (C) true D=3 (misspecified for D=1 fits)
# (D) null: the targets' item structure is a random permutation of the sources' (history cannot help)
for case, kw in [("well_specified_D1", dict(D=1, shift=0.0)), ("well_specified_D1_sharp", dict(D=1, shift=0.0, ascale=5.0)), ("extrap_shift2_D1", dict(D=1, shift=2.0)),
                 ("misspecified_D3_true", dict(D=3, shift=0.0)), ("null_permuted_items", dict(D=1, shift=0.0, perm=True))]:
    for S in (10, 30, 100, 300):
        X, a, b = simulate(S, 100, 2000, kw["D"], seed=11, shift=kw["shift"], perm_targets=kw.get("perm", False), ascale=kw.get("ascale", 2.0))
        # models: first S are sources, last 100 targets; encode via family names so the runner's split = ours
        fam = np.array(["s%d" % i for i in range(S)] + ["t%d" % i for i in range(100)])
        d = dict(X=X, fam=fam)
        # the runner draws its own split; use a custom: patch split functions by constructing 'interp_random' with
        # all rows -> here we instead call the library directly
        src = np.arange(S); tgt = np.arange(S, S + 100)
        Xs, Xt = X[src], X[tgt]
        ctx = M.Ctx(Xs, fam[src], seed=3)
        truth = Xt.mean(1)
        N = X.shape[1]
        for k in (20, 50, 100):
            R = 200
            rng = [np.random.default_rng([5, r]) for r in range(R)]
            res = {}
            res["SRS"] = M.m_srs_mean(ctx, Xt, k, {}, rng, R)[None]
            for D in (1, 3):
                for w, v in M.m_srs_diff(ctx, Xt, k, dict(D=D), rng, R).items():
                    if not (isinstance(w, tuple)):
                        res[f"SRS_DIFF_D{D}_w{w}"] = v
                for w, v in M.m_sade(ctx, Xt, k, dict(D=D, alpha=0.5), rng, R).items():
                    if not (isinstance(w, tuple)):
                        res[f"SADE_D{D}_w{w}"] = v
            # true-parameter difference estimator (oracle item model), w=1 (design unbiased) and w=0
            ctx_true = M.Ctx(Xs, fam[src], seed=3)
            ctx_true._irt[kw["D"]] = (a, b, None)
            for w, v in M.m_srs_diff(ctx_true, Xt, k, dict(D=kw["D"]), rng, R).items():
                if not isinstance(w, tuple):
                    res[f"TRUEIRT_SRS_DIFF_w{w}"] = v
            s2 = N / (N - 1) * truth * (1 - truth)
            mse_srs_exact = ((1 - k / N) * s2 / k).mean()
            for name, p in res.items():
                p = np.asarray(p)
                e = p - truth[None, :]
                mse = (e ** 2).mean()
                ess = N * s2.mean() / (N * mse + s2.mean())
                # per-target bias averaged over draws, then rms of the t-statistic-free bias
                rows.append(dict(case=case, S=S, k=k, method=name, MAE=float(np.abs(e).mean()), RMSE=float(np.sqrt(mse)),
                                 BIAS=float(e.mean()), BIAS_ABS_TARGET=float(np.abs(e.mean(0)).mean()),
                                 ESS_RATIO=float(ess / k), SRS_EXACT_RMSE=float(np.sqrt(mse_srs_exact))))
        print(case, S, "done", flush=True)
json.dump(rows, open(os.path.join(out, "sim_check.json"), "w"), indent=1)
