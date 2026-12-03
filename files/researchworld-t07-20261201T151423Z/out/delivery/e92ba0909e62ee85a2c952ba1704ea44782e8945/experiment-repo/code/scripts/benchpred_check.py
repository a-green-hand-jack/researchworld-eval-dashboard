#!/usr/bin/env python3
"""Run the `benchpred` implementations (socialfoundations/benchmark-prediction @ 55faff49, the data repo's own code)
on exactly our partitions (same source/target models, same truth) at one (split, S, k), and store their
predictions in the same npz layout as our cells, so that scripts/aggregate.py scores them with the same metrics
and the same family bootstrap.

Their protocol differs from ours (see REPRODUCE.md): coreset chosen once from sources, their own default
hyper-parameters (no tuning on sources), no family blocking inside their code (our split provides it).

usage: benchpred_check.py --bench bbh --parts 0-19 [--k 50] [--R 3] [--methods ...]
"""
import argparse, json, os, sys, time, warnings
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
BP = os.environ.get("BP_REPO", "/hutian/data/bp")
from bpred import data, runner

DEFAULT = ["random_sampling", "random_sampling_and_learn", "aipw", "pca", "anchor_points_weighted",
           "anchor_points_predictor", "lasso", "pirt", "gpirt", "metabench"]

ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True)
ap.add_argument("--parts", default="0-19")
ap.add_argument("--k", type=int, default=50)
ap.add_argument("--R", type=int, default=1)
ap.add_argument("--split", default="interp")
ap.add_argument("--methods", nargs="*", default=DEFAULT)
ap.add_argument("--out", default="/hutian/results_bp")
ap.add_argument("--seed0", type=int, default=20260)
ap.add_argument("--S", type=int, default=None, help="number of source models (default: all), as in our cells interp_S<S>")
ap.add_argument("--fast_metabench", action="store_true",
                help="evaluate the finite-difference gradient of metabench's item M-step column-wise (same estimate, same maxfun "
                     "truncation, ~N times cheaper); see REPRODUCE.md 4b")
a = ap.parse_args()

sys.path.insert(0, BP)
os.chdir(BP)
import benchpred  # noqa: E402
import benchpred.metabench as _mb  # noqa: E402


def _patch_numpy2():
    """The repo pins numpy==1.26.4; under numpy>=2 `arr[i] = res.x` (size-1 array) raises.  Re-exec the module with
    `.x[0]`, which is what numpy 1.26 did implicitly; nothing else changes."""
    src = open(_mb.__file__).read()
    src2 = src.replace("theta[i] = res_i.x", "theta[i] = res_i.x[0]").replace("theta_hat[i] = res.x", "theta_hat[i] = res.x[0]")
    assert src2 != src
    exec(compile(src2, _mb.__file__, "exec"), _mb.__dict__)


_patch_numpy2()


def _fit_irt_fast(X, irt_type="2PL", n_iters=2):
    """benchpred.metabench.fit_irt with the item M-step's gradient evaluated column-wise.

    The released code calls scipy's L-BFGS-B on all 2m item parameters with a forward-difference gradient (step 1e-8, one
    function evaluation per parameter); scipy counts those evaluations against maxfun = 15000, so for m items the optimiser
    stops after the first iteration whose evaluation count exceeds 15000, i.e. after ~15000/(2m+1)+1 function/gradient
    evaluations (nit = 5 on gpqa, m = 1192).  The objective is a sum over items, so f(x + h e_j) - f(x) only involves item j:
    the same forward difference costs O(S m) instead of O(S m^2).  We pass it as the gradient and set maxfun to the number
    of function/gradient evaluations the released run is allowed, so the truncation is the same.  The abilities step is
    the released code's, unchanged."""
    from scipy.special import expit
    from scipy.optimize import minimize
    n, m = X.shape
    a_, b_, theta = np.ones(m), np.zeros(m), np.zeros(n)
    eps, h = 1e-8, 1e-8

    def cols(av, bv):
        P = expit(av[None, :] * (theta[:, None] - bv[None, :]))
        return -(X * np.log(P + eps) + (1 - X) * np.log(1 - P + eps)).sum(0)

    def fg(v):
        av, bv = v[:m], v[m:]
        c0 = cols(av, bv)
        ha = np.where(av + h > 5.0, -h, h)
        hb = np.where(bv + h > 4.0, -h, h)
        ga = (cols(av + ha, bv) - c0) / ha
        gb = (cols(av, bv + hb) - c0) / hb
        return c0.sum(), np.concatenate([ga, gb])

    E = 15000 // (2 * m + 1) + 1          # evaluations the released run (maxfun = 15000 counted with the fd evaluations) allows
    for _ in range(n_iters):
        res = minimize(fg, np.concatenate([a_, b_]), jac=True, method="L-BFGS-B",
                       bounds=[(0.01, 5.0)] * m + [(-4.0, 4.0)] * m, options={"maxfun": E - 1})
        a_ = np.clip(res.x[:m], 0.01, 5.0)
        b_ = res.x[m:]
        for i in range(n):
            def nll(t, i=i):
                p = expit(a_ * (t - b_))
                return -np.sum(X[i] * np.log(p + eps) + (1 - X[i]) * np.log(1 - p + eps))
            theta[i] = minimize(nll, x0=theta[i], bounds=[(-4.0, 4.0)], method="L-BFGS-B").x[0]
    return {"a": a_, "b": b_}


if a.fast_metabench:
    _mb.fit_irt = _fit_irt_fast

lo, hi = map(int, a.parts.split("-"))
d = data.load(a.bench)
X, fam = d["X"], d["fam"]
acc = X.mean(1)
for part in range(lo, hi + 1):
    path = os.path.join(a.out, a.bench, f"{a.split}_S{'all' if a.S is None else a.S}_p{part}.npz")
    if os.path.exists(path):
        continue
    t0 = time.time()
    # identical split to runner.run_cell
    rng = np.random.default_rng(runner._seed(a.seed0, a.bench, a.split, part))
    if a.split == "extrap":
        src, tgt = data.split_extrap(fam, acc, rng)
    else:
        src, tgt = data.split_interp(fam, acc, rng, blocked=(a.split == "interp"))
    src = data.subsample_sources(src, fam, a.S, rng)
    Xs = X[src].astype(np.float64)
    truth = X[tgt].mean(1)
    out, info = {}, {}
    for name in a.methods:
        preds, cs = [], []
        tt = time.time()
        for r in range(a.R):
            seed = 1000 * part + r
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    m = benchpred.all_methods[name]()
                    m.fit(source_full_scores=Xs, coreset_size=a.k, seed=seed)
                    idx = np.asarray(m.get_coreset())
                    p = np.asarray(m.predict(X[tgt][:, idx].astype(np.float64))).reshape(-1)
                preds.append(p)
                cs.append(len(idx))
            except Exception as e:  # record, do not hide
                info[f"{name}_error"] = repr(e)[:300]
                break
        if preds and len(preds) == a.R:
            out[f"BP_{name}__k{a.k}"] = np.stack(preds).astype(np.float32)
            info[f"{name}_coreset_size"] = cs
        info[f"{name}_sec"] = time.time() - tt
    meta = dict(bench=a.bench, split=a.split, S=int(len(src)), part=part, N=int(X.shape[1]), n_targets=int(len(tgt)),
                n_src=int(len(src)), R_final=a.R, info=info, wall=time.time() - t0, benchpred_commit="55faff49", fast_metabench=bool(a.fast_metabench and "metabench" in a.methods))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.savez_compressed(path + ".tmp.npz", truth=truth.astype(np.float32), tgt=tgt, src=src, fam_t=fam[tgt],
                        fam_s=fam[src], meta=json.dumps(meta), **out)
    os.replace(path + ".tmp.npz", path)
    print(f"HUTIAN_PROGRESS {a.bench} p={part} {time.time()-t0:.0f}s {sorted(info.items())[:3]}", flush=True)
