"""Estimators and hyper-parameter tuning (sources only, inner replay of the regime)."""
import zlib
import numpy as np
import torch
from .irt import fit_lf, irt_pieces
from .designs import draw_design, DesignCtx
from .data import make_splits

EST = ["mean", "const", "calib", "ridge", "knn", "irt0", "pirt", "diff_cf", "diff_naive", "irt_lamhat",
       # lambda grid on the tuned predictor class of diff_cf: cross-fitted (cf) and naive (in-sample) residual
       "lam25_cf", "lam50_cf", "lam25_naive", "lam50_naive", "pirt_naive",
       # same grid on a fixed Rasch predictor (prior scale 1)
       "r_irt0", "r_pirt", "r_lam25", "r_lam50", "r_diff_cf", "r_diff_naive"]
CLASSES = [("rasch", 1), ("lf", 2), ("lf", 4), ("lf", 8)]
PRIORS = [1.0, 8.0]
RIDGE_A = [1e-3, 1e-2, 1e-1, 1.0, 10.0]
KNN_K = [3, 5, 10, 20]
LAMBDAS = ["0", "n/N", "0.25", "0.5", "1"]


def seed_of(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode()) % (2 ** 32)


def lam_value(l, n, N):
    return n / N if l == "n/N" else float(l)


def ridge_pred(Xs, ys, Xt, idx, a):
    F = Xs[:, idx].astype(np.float64); mu = F.mean(0)
    Fc = F - mu
    K = Fc @ Fc.T
    reg = a * np.trace(K) / len(K)
    if reg <= 0:  # the queried items have no variance over the sources (only seen with 10 sources on very hard benchmarks): ridge = source mean
        return np.full(len(Xt), ys.mean())
    alpha = np.linalg.solve(K + reg * np.eye(len(K)), ys - ys.mean())
    return ys.mean() + ((Xt[:, idx] - mu) @ Fc.T) @ alpha


def knn_pred(Xs, ys, Xt, idx, k):
    A = Xt[:, idx].astype(np.float32); B = Xs[:, idx].astype(np.float32)
    ag = A @ B.T + (1 - A) @ (1 - B).T
    k = min(k, len(B))
    nn = np.argpartition(-ag, k - 1, axis=1)[:, :k]
    return ys[nn].mean(1)


def calib_pred(Xs, ys, Xt, idx, w):
    xs = (Xs[:, idx] * w).sum(1); xt = (Xt[:, idx] * w).sum(1)
    A = np.stack([np.ones_like(xs), xs], 1)
    coef = np.linalg.lstsq(A, ys, rcond=None)[0]
    return coef[0] + coef[1] * xt


def all_estimates(Xs, ys, Xt, idx, w, N, hp, models, rng):
    """Predictions of every estimator for the targets Xt (T, N) given the sample idx with weights w."""
    n = len(idx)
    out = {}
    Y = Xt[:, idx].astype(np.float32)
    ybar = (Y * w).sum(1)
    out["mean"] = ybar
    out["const"] = np.full(len(Xt), ys.mean())
    out["calib"] = calib_pred(Xs, ys, Xt, idx, w)
    out["ridge"] = ridge_pred(Xs, ys, Xt, idx, hp["ridge"])
    out["knn"] = knn_pred(Xs, ys, Xt, idx, hp["knn"])
    cache = {}

    def pieces(ci, pr):
        key = (ci, pr)
        if key not in cache:
            cache[key] = irt_pieces(models[ci], Y, idx, w, pr, rng=np.random.default_rng(rng.integers(1 << 30)))
        return cache[key]

    ci, pr = hp["irt0"]; out["irt0"] = pieces(ci, pr)["fN"]
    ci, pr = hp["pirt"]; q = pieces(ci, pr); out["pirt"] = q["fN"] + (n / N) * q["rcf"]
    ci, pr = hp["diff_cf"]; q = pieces(ci, pr); out["diff_cf"] = q["fN"] + q["rcf"]
    out["diff_naive"] = q["fN"] + q["rnaive"]
    ci, pr, lam = hp["irt_lamhat"]; q = pieces(ci, pr); out["irt_lamhat"] = q["fN"] + lam_value(lam, n, N) * q["rcf"]
    ci, pr = hp["diff_cf"]; q = pieces(ci, pr)
    out["lam25_cf"] = q["fN"] + 0.25 * q["rcf"]; out["lam50_cf"] = q["fN"] + 0.5 * q["rcf"]
    out["lam25_naive"] = q["fN"] + 0.25 * q["rnaive"]; out["lam50_naive"] = q["fN"] + 0.5 * q["rnaive"]
    out["pirt_naive"] = q["fN"] + (n / N) * q["rnaive"]
    # interval half-width ingredient of the difference estimator (finite-population corrected, equal-weight formula)
    se = np.sqrt(q["rvar"] / n * max(1 - n / N, 0.0))
    q = pieces(0, 1.0)
    out["r_irt0"] = q["fN"]; out["r_pirt"] = q["fN"] + (n / N) * q["rcf"]
    out["r_lam25"] = q["fN"] + 0.25 * q["rcf"]; out["r_lam50"] = q["fN"] + 0.5 * q["rcf"]
    out["r_diff_cf"] = q["fN"] + q["rcf"]; out["r_diff_naive"] = q["fN"] + q["rnaive"]
    out["_se_diff_cf"] = se
    return out


def tune(Xs, names_s, regime, bench, sid, threads=None, R_in=3, frac=0.05, iters=300):
    """Choose hyper-parameters on the sources only: replay the regime inside the sources, n/N = frac."""
    N = Xs.shape[1]
    n = max(10, int(round(frac * N)))
    sp = make_splits(Xs, names_s, regimes=(regime,), seed=seed_of("inner", bench, regime, sid) % 10000, nfold=4)[0]
    Xi, yi = Xs[sp.src], Xs[sp.src].mean(1)
    Xt = Xs[sp.tgt]; yt = Xt.mean(1)
    models = [fit_lf(Xi, k, rasch=(c == "rasch"), iters=iters, seed=0) for c, k in CLASSES]
    ctx = DesignCtx(Xi, models[2])
    draws = []
    for d in range(R_in):
        rng = np.random.default_rng(seed_of("inner-draw", bench, regime, sid, d))
        idx, w = draw_design("random", ctx, n, rng, d)
        draws.append((idx, w))
    errs = {}  # variant -> list of mean abs error per candidate
    def add(key, pred):
        errs.setdefault(key, []).append(np.abs(pred - yt).mean())
    for idx, w in draws:
        for a in RIDGE_A:
            add(("ridge", a), ridge_pred(Xi, yi, Xt, idx, a))
        for k in KNN_K:
            add(("knn", k), knn_pred(Xi, yi, Xt, idx, k))
        Y = Xt[:, idx].astype(np.float32)
        for ci in range(len(CLASSES)):
            for pr in PRIORS:
                q = irt_pieces(models[ci], Y, idx, w, pr, rng=np.random.default_rng(1))
                add(("irt0", ci, pr), q["fN"])
                add(("pirt", ci, pr), q["fN"] + (n / N) * q["rcf"])
                add(("diff_cf", ci, pr), q["fN"] + q["rcf"])
                for l in LAMBDAS:
                    add(("lam", ci, pr, l), q["fN"] + lam_value(l, n, N) * q["rcf"])
    mean_err = {k: float(np.mean(v)) for k, v in errs.items()}
    def best(prefix):
        c = {k: v for k, v in mean_err.items() if k[0] == prefix}
        return min(c, key=c.get)
    hp = {"ridge": best("ridge")[1], "knn": best("knn")[1]}
    for v in ["irt0", "pirt", "diff_cf"]:
        k = best(v); hp[v] = (k[1], k[2])
    k = best("lam"); hp["irt_lamhat"] = (k[1], k[2], k[3])
    inner_mean_mae = float(np.mean([np.abs(Xt[:, idx].astype(float) @ w - yt).mean() for idx, w in draws]))
    return hp, dict(inner_n=n, inner_tgt=len(sp.tgt), inner_src=len(sp.src), inner_random_mae=inner_mean_mae,
                    inner_best={str(k): v for k, v in mean_err.items() if True})
