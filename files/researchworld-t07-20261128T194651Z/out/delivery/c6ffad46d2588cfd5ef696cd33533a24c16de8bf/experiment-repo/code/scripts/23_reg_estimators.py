"""Tuned `reg_random` (analysis request #10) and the inner-CV scores of `reg_random` / `aipw_published` for the best-of-all-existing reference.
  python -I code/scripts/23_reg_estimators.py outer BENCH PROTO OUTCSV [D_topk=200] [D_family=50] [split ids]
  python -I code/scripts/23_reg_estimators.py inner BENCH PROTO OUTCSV [D=50] [ns] [split ids]
PROTO: extrap | interp_family | interp_family2.
`reg_random` (benchpred RandomSamplingAndLearn, as in bpred/core.py): ridge of the source models' full-benchmark accuracy on their responses to
the n sampled items, sklearn RidgeCV with its default grid (0.1, 1, 10; leave-one-model-out), applied to the test model's n responses.
Tuned variants (same regression, same n sampled items, larger grid ALPHAS_T = 10^{-2..5}; the alpha is chosen from source models only):
  reg_random_tuned          10-fold cross-validation over the source models, folds make_folds(Ms, 10, rng([seed, 999])) as the `auto` predictor
  reg_random_tuned_replay   one alpha per (split, n): the outer protocol replayed inside the source set (as 17_inner_cv.py; 20 draws), alpha with the
                            smallest RMSE on the held-out pseudo-test models
`outer` reproduces the outer cell design of 10_run.py (seed 10000*(r+1)+n, draw d: rng([seed, d]), Sn = sorted first n of permutation(N)) and writes unit rows
(split, model, n, se, ae, err, truth) like 40_analyze.py's units; `reg_random` is recomputed there as a check against the stored cells.
`inner` scores reg_random and aipw_published by the replay of 22_inner_cv_estimators.py (seed 10000*(r+1)+n+177)."""
import sys, os, time, csv
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np, pandas as pd
from sklearn.linear_model import RidgeCV, Ridge
from bpred import data, splits, predict as P

ALPHAS_T = 10.0 ** np.arange(-2, 6)


def ridge_path(Xtr, ztr, alphas):
    """intercept + coefficients of ridge regression of ztr on Xtr for each alpha (features and target centred on the training rows)"""
    mu = Xtr.mean(0); zb = ztr.mean(); Xc = Xtr - mu
    w, V = np.linalg.eigh(Xc.T @ Xc)
    b = V.T @ (Xc.T @ (ztr - zb))
    out = []
    for a in alphas:
        beta = V @ (b / (np.maximum(w, 0) + a))
        out.append((zb - mu @ beta, beta))
    return out


def cv_alpha(Xs, z, folds, alphas):
    sse = np.zeros(len(alphas))
    for f in folds:
        m = np.ones(len(z), bool); m[f] = False
        for k, (c, beta) in enumerate(ridge_path(Xs[m], z[m], alphas)):
            sse[k] += ((Xs[f] @ beta + c - z[f]) ** 2).sum()
    return int(np.argmin(sse))


def reg_default(A, Y, Sn):
    return RidgeCV().fit(A[:, Sn], A.mean(1)).predict(Y[:, Sn])


def aipw_pub(A, Y, Sn, N):
    n = len(Sn); rest = np.setdiff1d(np.arange(N), Sn)
    xtr, xte = A[:, Sn].T, A[:, rest].T
    r = Ridge(alpha=10).fit(xtr, Y[:, Sn].T)
    ptr, pte = r.predict(xtr), r.predict(xte)
    return (Y[:, Sn].T - ptr).mean(0) / (1 + n / len(rest)) + pte.mean(0)


def plans_of(proto, X, names, acc):
    gr = data.groups(names)
    if proto == "extrap":
        return [(0, *splits.extrap_topk(acc))], gr
    if proto in ("interp_family", "interp_family2"):
        if gr is None: sys.exit(0)
        base = 7000 if proto == "interp_family" else 7100
        return [(r, *splits.interp_family(gr, np.random.default_rng(base + r))) for r in range(4)], gr
    raise SystemExit("unknown proto")


def inner_split(proto, r, accs, gr, src):
    if proto == "extrap": return splits.extrap_topk(accs)
    return splits.interp_family(gr[src], np.random.default_rng(9000 + r))


def alpha_replay(Ain, Yout, N, n, seed, D=20):
    theta = Yout.mean(1); sse = np.zeros(len(ALPHAS_T))
    for d in range(D):
        rng = np.random.default_rng([seed, d, 55]); Sn = np.sort(rng.permutation(N)[:n])
        for k, (c, beta) in enumerate(ridge_path(Ain[:, Sn], Ain.mean(1), ALPHAS_T)):
            sse[k] += ((Yout[:, Sn] @ beta + c - theta) ** 2).mean()
    return int(np.argmin(sse))


def outer(bench, proto, outcsv, Dk, Df, only=None):
    X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
    plans, gr = plans_of(proto, X, names, acc)
    ids = np.array(names if names is not None else [f"m{i}" for i in range(M)])   # benchmarks without model names (legalbench) get m{row}, as in 30_export.py
    rows = []
    for (r, src, tst) in plans:
        if only is not None and r not in only: continue
        A = X[src]; Y = X[tst]; Ms = len(src); T = len(tst); theta = Y.mean(1)
        Dr = Dk if proto == "extrap" else Df
        Ain = Aout = None
        i_in, i_out = inner_split(proto, r, A.mean(1), gr, src)
        Ain, Yin = A[i_in], A[i_out]
        z = A.mean(1)
        for n in (25, 50, 100, 200):
            t0 = time.time(); seed = 10000 * (r + 1) + n
            est = {m: np.full((Dr, T), np.nan) for m in ("reg_random", "reg_random_tuned", "reg_random_tuned_replay")}
            ka = alpha_replay(Ain, Yin, N, n, seed)
            chosen = []
            for d in range(Dr):
                rng = np.random.default_rng([seed, d]); Sn = np.sort(rng.permutation(N)[:n])
                est["reg_random"][d] = reg_default(A, Y, Sn)
                folds = P.make_folds(Ms, 10, np.random.default_rng([seed, 999, d]))
                k = cv_alpha(A[:, Sn], z, folds, ALPHAS_T); chosen.append(k)
                path = ridge_path(A[:, Sn], z, ALPHAS_T)
                for m, kk in (("reg_random_tuned", k), ("reg_random_tuned_replay", ka)):
                    c, beta = path[kk]; est[m][d] = Y[:, Sn] @ beta + c
            for m, e in est.items():
                err = e - theta[None]
                for j in range(T):
                    rows.append(dict(benchmark=bench, protocol=proto, split_id=r, n=n, method=m, model=ids[tst][j], se=float((err[:, j] ** 2).mean()),
                                     ae=float(np.abs(err[:, j]).mean()), err=float(err[:, j].mean()), truth=float(theta[j]), n_items=n,
                                     alpha_cv_median=float(np.median(ALPHAS_T[chosen])) if m == "reg_random_tuned" else (float(ALPHAS_T[ka]) if m.endswith("replay") else np.nan)))
            print(f"{bench} {proto} split{r} n={n} D={Dr} T={T} Ms={Ms} {time.time()-t0:.0f}s", flush=True)
        os.makedirs(os.path.dirname(os.path.abspath(outcsv)), exist_ok=True)
        pd.DataFrame(rows).to_csv(outcsv, index=False)


def inner(bench, proto, outcsv, D, ns, only):
    X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
    plans, gr = plans_of(proto, X, names, acc)
    rows = []
    if os.path.exists(outcsv): rows = list(csv.DictReader(open(outcsv)))
    done = {(int(r["split"]), int(r["n"])) for r in rows}
    os.makedirs(os.path.dirname(os.path.abspath(outcsv)), exist_ok=True)
    for (r, src, tst) in plans:
        if only is not None and r not in only: continue
        A = X[src]; i_in, i_out = inner_split(proto, r, A.mean(1), gr, src)
        Ain, Yout = A[i_in], A[i_out]; theta = Yout.mean(1); T = len(i_out)
        for n in ns:
            if (r, n) in done: continue
            t0 = time.time(); seed = 10000 * (r + 1) + n + 177
            est = {m: np.full((D, T), np.nan) for m in ("reg_random", "aipw_published")}
            for d in range(D):
                rng = np.random.default_rng([seed, d]); Sn = np.sort(rng.permutation(N)[:n])
                est["reg_random"][d] = reg_default(Ain, Yout, Sn); est["aipw_published"][d] = aipw_pub(Ain, Yout, Sn, N)
            for m, e in est.items():
                rows.append(dict(benchmark=bench, protocol=proto, split=r, n=n, method=m, inner_rmse=float(np.sqrt(np.mean((e - theta[None]) ** 2))),
                                 inner_T=T, inner_Ms=len(i_in), seeds=D))
            with open(outcsv, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
            print(f"{bench} {proto} split{r} n={n} inner T={T} Ms={len(i_in)} {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    mode, bench, proto, outcsv = sys.argv[1:5]
    if mode == "outer":
        outer(bench, proto, outcsv, int(sys.argv[5]) if len(sys.argv) > 5 else 200, int(sys.argv[6]) if len(sys.argv) > 6 else 50,
              [int(x) for x in sys.argv[7].split(",")] if len(sys.argv) > 7 else None)
    else:
        inner(bench, proto, outcsv, int(sys.argv[5]) if len(sys.argv) > 5 else 50,
              [int(x) for x in sys.argv[6].split(",")] if len(sys.argv) > 6 else [25, 50, 100, 200],
              [int(x) for x in sys.argv[7].split(",")] if len(sys.argv) > 7 else None)
