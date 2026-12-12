"""Synthetic validation (K0/K1): logistic latent worlds of controlled dimension and misspecification; bias, MAE and 95%
interval coverage of the sample mean, the model (lambda=0), the naive in-sample residual and the cross-fitted difference
estimator, for equal-weight and unequal-weight designs.
python code/scripts/synthetic.py --world 2pl --shift 0 --reps 40 --out results/synthetic/2pl_s0.csv
Worlds: rasch (exact Rasch), 2pl (one dimension, item discriminations), 3d (three-dimensional logistic).
shift: mean shift (in sd of the source ability) of the targets, 0 = in range, 2 = extrapolated."""
import argparse, os, sys, time, zlib
import numpy as np, pandas as pd, torch
import os as _os; sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
from fewitems.irt import fit_lf, irt_pieces
from fewitems.designs import DesignCtx, draw_design

NS = [10, 25, 50, 100]
DESIGNS = ["random", "strat", "anchor", "uneq"]


def world(rng, kind, M, T, N, shift):
    d = 3 if kind == "3d" else 1
    V = rng.normal(0, 1, (N, d))
    if kind == "rasch":
        V[:] = 1.0
    else:
        V[:, 0] = np.exp(rng.normal(0, 0.3, N))
        V[:, 1:] *= 0.7
    b = rng.normal(0, 1.2, N)
    th = rng.normal(0, 1, (M, d)); tt = rng.normal(0, 1, (T, d)); tt[:, 0] += shift
    f = lambda t: 1 / (1 + np.exp(-(t @ V.T + b)))
    return (rng.random((M, N)) < f(th)).astype(np.uint8), (rng.random((T, N)) < f(tt)).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True); ap.add_argument("--shift", type=float, required=True)
    ap.add_argument("--reps", type=int, default=40); ap.add_argument("--draws", type=int, default=5)
    ap.add_argument("--N", type=int, default=1000); ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    rows, t0 = [], time.time()
    for rep in range(a.reps):
        seed = zlib.crc32(f"{a.world}|{a.shift}|{rep}".encode())
        rng = np.random.default_rng(seed)
        Xs, Xt = world(rng, a.world, 200, 60, a.N, a.shift)
        y = Xt.mean(1)
        for cls, k, rasch in (("rasch", 1, True), ("lf4", 4, False)):
            m = fit_lf(Xs, k, rasch=rasch, iters=250, seed=rep)
            ctx = DesignCtx(Xs, fit_lf(Xs, 4, iters=250, seed=rep) if rasch else m)
            for design in DESIGNS:
                for n in NS:
                    for d in range(a.draws):
                        idx, w = draw_design(design, ctx, n, rng, seed % 100000 + d)
                        Y = Xt[:, idx].astype(np.float32)
                        q = irt_pieces(m, Y, idx, w, 1.0, rng=rng)
                        qml = irt_pieces(m, Y, idx, w, 1e4, rng=rng)  # ~ maximum likelihood ability
                        nn = len(idx)
                        fpc = max(1 - nn / a.N, 0.0)
                        se_mean = np.sqrt(np.clip(q["ybar"] * (1 - q["ybar"]), 1e-4, None) / nn * fpc)
                        se_diff = np.sqrt(q["rvar"] / nn * fpc)
                        est = {"mean": (q["ybar"], se_mean), "irt0": (q["fN"], None),
                               "pirt": (q["fN"] + nn / a.N * q["rcf"], None),
                               "diff_naive": (q["fN"] + q["rnaive"], se_diff), "diff_cf": (q["fN"] + q["rcf"], se_diff),
                               "irt0_ml": (qml["fN"], None), "diff_naive_ml": (qml["fN"] + qml["rnaive"], se_diff),
                               "diff_cf_ml": (qml["fN"] + qml["rcf"], se_diff)}
                        for name, (e, se) in est.items():
                            err = e - y
                            rows.append(dict(world=a.world, shift=a.shift, predictor=cls, design=design, n=nn, estimator=name,
                                             rep=rep, draw=d, bias=float(err.mean()), mae=float(np.abs(err).mean()),
                                             cover=np.nan if se is None else float((np.abs(err) <= 1.96 * se).mean()),
                                             width=np.nan if se is None else float((2 * 1.96 * se).mean()),
                                             naive_resid_abs=float(np.abs(q["rnaive"]).mean()) if name == "diff_naive" else np.nan,
                                             naive_resid_abs_ml=float(np.abs(qml["rnaive"]).mean()) if name == "diff_naive_ml" else np.nan))
        print(a.world, a.shift, rep, f"{time.time()-t0:.0f}s", flush=True)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    pd.DataFrame(rows).to_csv(a.out, index=False)


if __name__ == "__main__":
    main()
