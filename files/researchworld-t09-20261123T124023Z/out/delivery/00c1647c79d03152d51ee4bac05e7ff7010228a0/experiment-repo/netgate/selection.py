"""Post-selection regression estimators and the D4 degree-transport diagnostic (PREREG.md addendum, grid e11)."""
import itertools

import numpy as np

from . import estimators as E

LIB_NAMES = ["1", "z", "g", "g2", "g3", "zg", "zg2", "h2", "ld"]


def _lib(s, ctx):
    g, z = s["g1"], s["z"]
    ld = np.log(ctx.deg); ld = (ld - ld.mean()) / (ld.std() + 1e-12)
    return np.column_stack([np.ones(ctx.n), z, g, g ** 2, g ** 3, z * g, z * g ** 2, s["g2"], ld])


BASE = [0, 1, 2]
OPT = [3, 4, 5, 6, 7, 8]


def _corner_D(ctx):
    return (_lib(ctx.corner(1), ctx) - _lib(ctx.corner(0), ctx)).mean(0)


def _ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    r = y - X @ beta
    return beta, float(r @ r)


def _best_subset(X, y, crit):
    n = len(y)
    best = (np.inf, None)
    for k in range(len(OPT) + 1):
        for sub in itertools.combinations(OPT, k):
            cols = BASE + list(sub)
            _, rss = _ols(X[:, cols], y)
            m = len(cols)
            c = n * np.log(max(rss, 1e-300) / n) + (2 * m if crit == "aic" else m * np.log(n))
            if c < best[0]:
                best = (c, cols)
    return best[1]


def selection_estimates(ctx, st, y, rng, lasso=True):
    X = _lib(st, ctx)
    D = _corner_D(ctx)
    out = {}
    for crit in ("aic", "bic"):
        cols = _best_subset(X, y, crit)
        beta, _ = _ols(X[:, cols], y)
        out[f"REG-{crit.upper()}"] = float(D[cols] @ beta)
        out[f"REG-{crit.upper()}_k"] = len(cols) - 3
        out[f"REG-{crit.upper()}_sel"] = "".join(str(int(c in cols)) for c in OPT)
        perm = rng.permutation(ctx.n)
        a, b = perm[: ctx.n // 2], perm[ctx.n // 2:]
        cs = _best_subset(X[a], y[a], crit)
        beta, _ = _ols(X[b][:, cs], y[b])
        out[f"REG-{crit.upper()}-split"] = float(D[cs] @ beta)
    if lasso:
        from sklearn.linear_model import LassoCV
        from sklearn.model_selection import KFold
        Z = X[:, 1:]
        mu, sd = Z.mean(0), Z.std(0) + 1e-12
        m = LassoCV(cv=KFold(5, shuffle=True, random_state=int(rng.integers(1 << 31))), alphas=40, max_iter=5000).fit((Z - mu) / sd, y)
        Dz = D[1:] / sd
        out["REG-LASSO"] = float(Dz @ m.coef_)
        out["REG-LASSO_k"] = int((np.abs(m.coef_[2:]) > 0).sum())
    return out


def d4(ctx, spec, st, y, tau_L, qlo=0.3, qhi=0.7, min_units=200, ratio=1.5):
    """Degree transport. Returns REG-D4 (estimator), d4 (|tau_L - tau_D4|, signed d4_s); NaN when not applicable."""
    out = dict(**{"REG-D4": np.nan}, d4=np.nan, d4_s=np.nan, d4_n_low=0)
    lo, hi = np.quantile(ctx.deg, qlo), np.quantile(ctx.deg, qhi)
    low = ctx.deg <= lo
    out["d4_n_low"] = int(low.sum())
    if low.sum() < min_units or hi / max(lo, 1e-9) < ratio:
        return out
    f = E.FEATURES["REG-Q"]
    Phi = f(st, ctx, spec)
    beta, *_ = np.linalg.lstsq(Phi[low], y[low], rcond=None)
    D = (f(ctx.corner(1), ctx, spec) - f(ctx.corner(0), ctx, spec)).mean(0)
    t = float(D @ beta)
    out["REG-D4"] = t
    out["d4_s"] = float(tau_L - t)
    out["d4"] = abs(out["d4_s"])
    return out
