"""Data-only diagnostics and intervals pre-registered in PREREG.md (D1 extrapolation validation, D2 family spread,
D3 curvature bound) plus bootstrap comparators.  Everything uses only (graph, z, y)."""
import numpy as np

from . import estimators as E


def _fit_pred(f, ctx, spec, st, y, fit, test):
    Phi = f(st, ctx, spec)
    beta, *_ = np.linalg.lstsq(Phi[fit], y[fit], rcond=None)
    return y[test] - Phi[test] @ beta


def d1(ctx, spec, st, y, feat="REG-L", qhi=0.8, qlo=0.2):
    f = E.FEATURES[feat]
    g = st["g1"]
    phat = st["z"].mean()
    hi, lo = np.quantile(g, qhi), np.quantile(g, qlo)
    up = g > hi
    low = g < lo
    out = dict(d1=np.nan, d1_e1=np.nan, d1_e0=np.nan)
    e1 = e0 = np.nan
    s1 = s0 = np.nan
    if up.sum() > 20 and (~up).sum() > 50:
        r = _fit_pred(f, ctx, spec, st, y, ~up, up)
        gap = g[up].mean() - g[~up].mean()
        e1 = r.mean() / gap * (1 - phat) if gap > 1e-9 else np.nan
        s1 = r.std() / np.sqrt(len(r)) / gap * (1 - phat) if gap > 1e-9 else np.nan   # iid standard error of e1 (dependence ignored)
    if low.sum() > 20 and (~low).sum() > 50:
        r = _fit_pred(f, ctx, spec, st, y, ~low, low)
        gap = g[~low].mean() - g[low].mean()
        e0 = r.mean() / gap * phat if gap > 1e-9 else np.nan
        s0 = r.std() / np.sqrt(len(r)) / gap * phat if gap > 1e-9 else np.nan
    out["d1_e1"], out["d1_e0"] = float(e1), float(e0)
    out["d1"] = float(abs(np.nan_to_num(e0) - np.nan_to_num(e1)))
    out["d1_se"] = float(np.sqrt(np.nansum([s1 ** 2, s0 ** 2])))
    return out


def d1c(ctx, spec, st, y, feat="REG-L", eps=0.1, min_tail=20):
    """PREREG amendment A1: D1 with the tails defined by observed corner mass, g >= 1-eps (treated corner) and g <= eps (control corner),
    instead of the 80/20 quantiles. A corner with fewer than `min_tail` tail units contributes nothing; `d1c_cov` = number of corners observed (0, 1, 2)."""
    f = E.FEATURES[feat]
    g = st["g1"]
    phat = st["z"].mean()
    up, low = g >= 1 - eps, g <= eps
    e1 = e0 = np.nan
    if up.sum() >= min_tail and (~up).sum() > 50:
        r = _fit_pred(f, ctx, spec, st, y, ~up, up)
        gap = g[up].mean() - g[~up].mean()
        e1 = r.mean() / gap * (1 - phat) if gap > 1e-9 else np.nan
    if low.sum() >= min_tail and (~low).sum() > 50:
        r = _fit_pred(f, ctx, spec, st, y, ~low, low)
        gap = g[~low].mean() - g[low].mean()
        e0 = r.mean() / gap * phat if gap > 1e-9 else np.nan
    cov = int(np.isfinite(e1)) + int(np.isfinite(e0))
    return dict(d1c=float(abs(np.nan_to_num(e0) - np.nan_to_num(e1))) if cov else np.nan, d1c_cov=cov,
                mass1=float(up.mean()), mass0=float(low.mean()))


def d4(ctx, spec, st, y, q=0.5):
    """PREREG amendment A1: degree transport. Fit REG-Q on the lowest-degree share q of units (deg <= q-quantile; they have wide g and reach the
    corners), predict the all-treated minus all-control contrast of ALL units under the assumption that the exposure response h does not depend on degree.
    Returns the transported estimate and the score |tau_hat(REG-L) - tau_hat(D4)|."""
    f = E.FEATURES["REG-Q"]
    low = ctx.deg <= np.quantile(ctx.deg, q)
    Phi = f(st, ctx, spec)
    D = (f(ctx.corner(1), ctx, spec) - f(ctx.corner(0), ctx, spec)).mean(0)
    if low.sum() < 100:
        return dict(d4_est=np.nan, d4=np.nan, d4_nlow=int(low.sum()))
    beta, *_ = np.linalg.lstsq(Phi[low], y[low], rcond=None)
    est = float(D @ beta)
    fl = E.reg_estimate("REG-L", ctx, spec, st, y)[0]
    return dict(d4_est=est, d4=abs(fl - est), d4_nlow=int(low.sum()))


def d3(ctx, spec, st, y, S):
    """Curvature bound from REG-Q: B = M_hat ((1-p)^2+p^2)/2, M_hat = 2|c2| + 4 se(c2)."""
    f = E.FEATURES["REG-Q"]
    Phi = f(st, ctx, spec)
    beta, *_ = np.linalg.lstsq(Phi, y, rcond=None)
    e = y - Phi @ beta
    s = Phi * e[:, None]
    if S is not None:
        meat = s.T @ (S @ s)
    else:
        meat = s.T @ s
    bread = np.linalg.pinv(Phi.T @ Phi)
    V = bread @ meat @ bread
    c2, se2 = beta[3], np.sqrt(max(V[3, 3], 0))
    M = 2 * abs(c2) + 4 * se2
    p = st["z"].mean()
    return dict(d3_c2=float(c2), d3_se2=float(se2), d3_B=float(M * ((1 - p) ** 2 + p ** 2) / 2))


def spread(ctx, spec, st, y, names=("REG-L", "REG-Q", "REG-G")):
    v = [E.reg_estimate(nm, ctx, spec, st, y)[0] for nm in names]
    return dict(d2=float((max(v) - min(v)) / 2))


def boot_pairs(ctx, spec, st, y, B=200, rng=None, feat="REG-L"):
    """Unit-pairs bootstrap (resample (z_i, g_i, y_i) rows, refit, predict corners); ignores network dependence."""
    f = E.FEATURES[feat]
    Phi = f(st, ctx, spec)
    D = (f(ctx.corner(1), ctx, spec) - f(ctx.corner(0), ctx, spec)).mean(0)
    n = len(y)
    est = np.empty(B)
    for b in range(B):
        i = rng.integers(0, n, n)
        est[b] = D @ np.linalg.lstsq(Phi[i], y[i], rcond=None)[0]
    return np.quantile(est, [0.025, 0.975])


def boot_blocks(ctx, spec, st, y, labels, B=200, rng=None, feat="REG-L"):
    """Cluster block bootstrap (resample Louvain blocks of units with replacement)."""
    f = E.FEATURES[feat]
    Phi = f(st, ctx, spec)
    D = (f(ctx.corner(1), ctx, spec) - f(ctx.corner(0), ctx, spec)).mean(0)
    K = labels.max() + 1
    idx = [np.where(labels == k)[0] for k in range(K)]
    est = np.empty(B)
    for b in range(B):
        ks = rng.integers(0, K, K)
        i = np.concatenate([idx[k] for k in ks])
        est[b] = D @ np.linalg.lstsq(Phi[i], y[i], rcond=None)[0]
    return np.quantile(est, [0.025, 0.975])
