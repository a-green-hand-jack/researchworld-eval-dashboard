"""Data-only diagnostics of extrapolation bias for the REG-L estimator (definitions fixed in docs/analysis_plan.md)."""
from __future__ import annotations
import numpy as np
from . import estimators as E


def _fit_pred(Xtr, ytr, Xte):
    G, beta = E._solve(Xtr, ytr)
    return Xte @ beta


def ev_scores(ctx, z, y, q=0.7, p_exp=2.0, feature="L", detail=None):
    """Extrapolation validation.  Treated corner: train on units with g <= q-quantile(g) (all z), hold out z=1 units above;
    control corner: train on g >= (1-q)-quantile, hold out z=0 units below.  EV_c = |mean(y - yhat)| * (D_c / D_h)^p_exp
    with D_h the exposure gap of the held-out units from the training centroid and D_c the gap of the corner.  EV = EV_1 + EV_0."""
    x = ctx.expo(z)
    X = E.design_matrix(ctx, feature, x)
    g = x["e1"]
    out = {}
    tot = 0.0
    ok = True
    for corner in (1, 0):
        if corner == 1:
            t = np.quantile(g, q); tr = g <= t; ho = (g > t) & (z == 1)
        else:
            t = np.quantile(g, 1 - q); tr = g >= t; ho = (g < t) & (z == 0)
        if ho.sum() < 5 or tr.sum() < 20:
            ok = False
            continue
        res = y[ho] - _fit_pred(X[tr], y[tr], X[ho])
        e = res.mean()
        gtr = g[tr].mean()
        Dh = abs(g[ho].mean() - gtr)
        Dc = abs((1.0 if corner == 1 else 0.0) - gtr)
        if Dh < 1e-9:
            ok = False
            continue
        out[f"e{corner}"] = e
        if detail is not None:      # raw pieces for the signed / noise-floor variants (se ignores dependence between units: a floor, not a CI)
            detail.update({f"e{corner}": e, f"s{corner}": (Dc / Dh) ** p_exp, f"se{corner}": res.std(ddof=1) / np.sqrt(ho.sum())})
        tot += abs(e) * (Dc / Dh) ** p_exp
    return tot if ok else np.nan


def diag_row(ctx, z, y, with_ml=False, seed=0):
    """All scores for one experiment. Returns dict with ev (q=.7, quadratic: primary), ev_lin (linear scaling), ev_q5 (q=.5),
    spread (max-min of tau_hat over L,Q,C3), spread_ml (adds GBM), mhat/bound_c (curvature test), sdy."""
    r = {}
    det = {}
    r["ev"] = ev_scores(ctx, z, y, 0.7, 2.0, detail=det)
    for k in ("e1", "e0", "s1", "s0", "se1", "se0"):
        r["ev_" + k] = det.get(k, np.nan)
    r["ev_lin"] = ev_scores(ctx, z, y, 0.7, 1.0)
    r["ev_q5"] = ev_scores(ctx, z, y, 0.5, 2.0)
    est = {}
    for nm in ("L", "Q", "C3"):
        rr = E.reg_ols(ctx, z, y, nm, want_lev=False)
        est[nm] = rr["est"]
        if nm == "Q":
            c2 = rr["beta"][3]
            gbar = ctx.W.dot(z).mean()
            r["mhat"] = 2 * abs(c2)
            r["bound_c"] = r["mhat"] * (gbar ** 2 + (1 - gbar) ** 2) / 2
    r["spread"] = max(est.values()) - min(est.values())
    if with_ml:
        est["GBM"] = E.reg_ml(ctx, z, y, "gbm", seed=seed)["est"]
        r["spread_ml"] = max(est.values()) - min(est.values())
    r["sdy"] = float(np.std(y))
    return r


def curv_row(ctx, z, y):
    """H9' (Brief rev. 5): the curvature rule of H7 and the exposure support, without the extrapolation-validation scores.  mhat = 2|c2| and
    bound_c = mhat (gbar^2 + (1-gbar)^2)/2 exactly as in diag_row (the rule is unchanged); c2 and its classical s.e., the sd of the
    exposure g and its 1%/99% quantiles describe how well the quadratic term is identified and how wide the exposure cloud is."""
    x = ctx.expo(z)
    X = E.design_matrix(ctx, "Q", x)
    G, beta = E._solve(X, y)
    n, q = X.shape
    r = y - X @ beta
    se_c2 = float(np.sqrt((r @ r) / (n - q) * np.linalg.inv(G)[3, 3]))
    g = x["e1"]
    gbar = g.mean()
    mhat = 2 * abs(beta[3])
    return dict(c2=float(beta[3]), se_c2=se_c2, mhat=mhat, bound_c=mhat * (gbar ** 2 + (1 - gbar) ** 2) / 2, sd_g=float(g.std()),
                g_q01=float(np.quantile(g, 0.01)), g_q99=float(np.quantile(g, 0.99)), gbar=float(gbar))


def _cluster_se(X, y, beta, t, blocks):
    """CR1 cluster-robust s.e. of t'beta (clusters = `blocks`): (K/(K-1)) ((n-1)/(n-q)) t' G^-1 (sum_c X_c' r_c r_c' X_c) G^-1 t."""
    n, q = X.shape
    r = y - X @ beta
    G = X.T @ X
    G[np.diag_indices_from(G)] += 1e-9 * np.trace(G) / G.shape[0]
    Gi = np.linalg.inv(G)
    K = int(blocks.max()) + 1
    S = np.zeros((K, q))
    np.add.at(S, blocks, X * r[:, None])
    M = S.T @ S * (K / (K - 1)) * ((n - 1) / (n - q))
    return float(np.sqrt(max(t @ Gi @ M @ Gi @ t, 0.0)))


def clr_row(ctx, z, y, blocks, names):
    """H9' added after the declaration (Brief rev. 6, items a and c).  REG-L coefficients (direct b_z, spillover b_g) with HC0 and cluster-robust s.e.,
    the conditioning of the two regressors (rho = corr(z, g), VIF = 1/(1-rho^2), condition number of their correlation matrix (1+|rho|)/(1-|rho|),
    sd of g), and the cluster-robust s.e. of the GATE estimate of REG-L (and REG-Q if it is in the estimator list)."""
    x = ctx.expo(z)
    out = {}
    for nm in [m for m in ("L", "Q") if m in names]:
        X = E.design_matrix(ctx, nm, x)
        G, beta = E._solve(X, y)
        t = (E.design_matrix(ctx, nm, ctx.corner(1)) - E.design_matrix(ctx, nm, ctx.corner(0))).mean(0)
        out[f"se_cr_{nm}"] = _cluster_se(X, y, beta, t, blocks)
        if nm == "L":
            q = X.shape[1]
            for j, lab in ((1, "z"), (2, "g")):
                ej = np.zeros(q); ej[j] = 1.0
                out[f"b_{lab}"] = float(beta[j])
                out[f"se_hc_b{lab}"] = E.hc_se(X, y, beta, ej)
                out[f"se_cr_b{lab}"] = _cluster_se(X, y, beta, ej, blocks)
    g = x["e1"]
    rho = float(np.corrcoef(z, g)[0, 1]) if z.std() > 0 and g.std() > 0 else np.nan
    out.update(rho_zg=rho, vif_zg=1.0 / (1.0 - rho ** 2), cond_zg=(1 + abs(rho)) / (1 - abs(rho)), sd_g_clr=float(g.std()))
    return out
