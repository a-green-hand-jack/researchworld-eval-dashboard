"""GATE estimators. Every estimator returns (tau1_hat, tau0_hat) arrays over replicates (NaN = undefined);
tau_hat = tau1_hat - tau0_hat. Regression estimators fit y on features phi(z, graph) and predict at the global
assignments z = 1 and z = 0 (features recomputed), tau1_hat = mean_i fhat_i(1), tau0_hat = mean_i fhat_i(0)."""
import numpy as np
import scipy.sparse as sp
from sklearn.linear_model import LassoCV


# ---------------------------------------------------------------- feature sets
def feature_matrix(name, E, ctx, mech=None):
    """E: exposure dict from Ctx.exposures. Returns (n, k, R). Columns are scaled to O(1)."""
    z, f, s, f2 = E["z"], E["f"], E["s"], E["f2"]
    dn = np.broadcast_to(E["d"] / ctx.dbar, z.shape)
    one = np.ones_like(z)
    sn = s / ctx.dbar
    if name == "lin_f":
        cols = [one, z, f]
    elif name == "lin_s":
        cols = [one, z, sn]
    elif name == "eng":
        cols = [one, z, f, sn, f2, dn]
    elif name == "eng_int":  # engineered + degree and treatment interactions
        cols = [one, z, f, sn, f2, dn, z * f, dn * f]
    elif name == "poly3":
        cols = [one, z, f, f ** 2, f ** 3, z * f, f2, f2 ** 2]
    elif name == "oracle":
        return mech.oracle_features(E)
    else:
        raise ValueError(name)
    return np.stack(cols, axis=1)


# ---------------------------------------------------------------- linear fits
def _standardise(X):
    """X (n,k,R) with first column = intercept. Returns Xs, mean, scale (per rep, per column)."""
    mu = X.mean(0, keepdims=True)
    sd = X.std(0, keepdims=True)
    sd = np.where(sd < 1e-12, 1.0, sd)
    mu[:, 0, :] = 0.0
    sd[:, 0, :] = 1.0
    return (X - mu) / sd, mu, sd


def ols_fit(X, Y, rcond=1e-10):
    """Batched OLS on standardised features. Returns beta in original units (k,R), residuals (n,R), (XtX)^-1-ish."""
    Xs, mu, sd = _standardise(X)
    XtX = np.einsum("nkr,nlr->rkl", Xs, Xs)
    Xty = np.einsum("nkr,nr->rk", Xs, Y)
    G = np.linalg.pinv(XtX, rcond=rcond, hermitian=True)
    b_s = np.einsum("rkl,rl->rk", G, Xty)
    resid = Y - np.einsum("nkr,rk->nr", Xs, b_s)
    return b_s, Xs, resid, G, mu[0], sd[0]  # mu, sd: (k,R)


def cf_mean_std(Xcf, mu, sd):
    """Column means of standardised counterfactual features, Xcf (n,k,1) -> (k,R)."""
    m = Xcf.mean(0)  # (k,1)
    return (m - mu) / sd


def linear_estimators(X, Y, X1, X0, cluster_C=None, rcond=1e-10, want_se=True):
    """OLS tau1, tau0 and standard errors of tau = tau1 - tau0 (HC1 and cluster-robust CR1)."""
    n, k, R = X.shape
    b_s, Xs, resid, G, mu, sd = ols_fit(X, Y, rcond)
    m1 = cf_mean_std(X1, mu, sd)
    m0 = cf_mean_std(X0, mu, sd)
    t1 = np.einsum("kr,rk->r", m1, b_s)
    t0 = np.einsum("kr,rk->r", m0, b_s)
    out = dict(tau1=t1, tau0=t0)
    if want_se:
        c = (m1 - m0).T  # (R,k)
        Xe = Xs * resid[:, None, :]
        meat = np.einsum("nkr,nlr->rkl", Xe, Xe)
        V = np.einsum("rkl,rlm,rmj->rkj", G, meat, G) * (n / max(n - k, 1))
        out["se_hc"] = np.sqrt(np.maximum(np.einsum("rk,rkl,rl->r", c, V, c), 0))
        if cluster_C is not None:
            Gc = cluster_C.shape[1]
            S = (cluster_C.T @ Xe.reshape(n, k * R)).reshape(Gc, k, R)
            meatc = np.einsum("ckr,clr->rkl", S, S)
            Vc = np.einsum("rkl,rlm,rmj->rkj", G, meatc, G) * (Gc / max(Gc - 1, 1)) * ((n - 1) / max(n - k, 1))
            out["se_cl"] = np.sqrt(np.maximum(np.einsum("rk,rkl,rl->r", c, Vc, c), 0))
    return out


def ridge_loo_estimators(X, Y, X1, X0, lams=(1e-3, 1e-2, 1e-1, 1.0, 10.0, 100.0)):
    """Ridge with leave-one-unit-out (closed form) choice of the penalty per replicate. Intercept unpenalised."""
    n, k, R = X.shape
    Xs, mu, sd = _standardise(X)
    mu, sd = mu[0], sd[0]
    m1 = cf_mean_std(X1, mu, sd)
    m0 = cf_mean_std(X0, mu, sd)
    t1 = np.empty(R)
    t0 = np.empty(R)
    chosen = np.empty(R)
    for r in range(R):
        x = Xs[:, :, r]
        y = Y[:, r]
        ym = y.mean()
        xs = x[:, 1:]
        U, sv, Vt = np.linalg.svd(xs - xs.mean(0), full_matrices=False)
        yc = y - ym
        best = (np.inf, None)
        Uty = U.T @ yc
        for lam in lams:
            shr = sv ** 2 / (sv ** 2 + lam * n)
            yhat = U @ (shr * Uty)
            h = (U ** 2) @ shr + 1.0 / n
            loo = ((yc - yhat) / (1 - h)) ** 2
            sc = loo.mean()
            if sc < best[0]:
                best = (sc, lam)
        lam = best[1]
        chosen[r] = lam
        beta = Vt.T @ ((sv / (sv ** 2 + lam * n)) * Uty)
        xm = xs.mean(0)
        b0 = ym - xm @ beta
        b = np.concatenate([[b0], beta])
        t1[r] = m1[:, r] @ b
        t0[r] = m0[:, r] @ b
    return dict(tau1=t1, tau0=t0, lam=chosen)


# ---------------------------------------------------------------- baselines
def dm(Z, Y):
    t = Z > 0.5
    t1 = (Y * t).sum(0) / np.maximum(t.sum(0), 1)
    t0 = (Y * ~t).sum(0) / np.maximum((~t).sum(0), 1)
    return dict(tau1=t1, tau0=t0)


def hajek(E, Y, pi1, pi0, theta):
    """Hajek (ratio) estimator of E[y | fully exposed treated] - E[y | fully exposed control]."""
    z, f = E["z"], E["f"]
    m1 = (z > 0.5) & (f >= theta - 1e-9)
    m0 = (z < 0.5) & ((1 - f) >= theta - 1e-9)
    w1 = m1 / pi1[:, None]
    w0 = m0 / pi0[:, None]
    s1, s0 = w1.sum(0), w0.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        t1 = (w1 * Y).sum(0) / s1
        t0 = (w0 * Y).sum(0) / s0
    t1 = np.where(m1.sum(0) > 0, t1, np.nan)
    t0 = np.where(m0.sum(0) > 0, t0, np.nan)
    return dict(tau1=t1, tau0=t0)


def eichhorn1(ctx, Z, Y, p):
    """Degree-1 pseudoinverse (unbiased for outcomes linear in z_j, j in closed neighbourhood) under independent
    Bernoulli(p) assignment: tau = mean_i y_i * sum_{j in N[i]} (z_j - p) / (p (1-p))."""
    zc = (Z - p) / (p * (1 - p))
    S = zc + ctx.A @ zc
    t = (S * Y).mean(0)
    return dict(tau=t, tau1=np.full(Z.shape[1], np.nan), tau0=np.full(Z.shape[1], np.nan))


def lasso_pool(X, Y, X1, X0, seed=0):
    """Han-Ugander-style (simplified) selected-feature regression: LassoCV over the candidate pool in X."""
    n, k, R = X.shape
    Xs, mu, sd = _standardise(X)
    mu, sd = mu[0], sd[0]
    m1 = cf_mean_std(X1, mu, sd)
    m0 = cf_mean_std(X0, mu, sd)
    t1, t0, nsel = np.empty(R), np.empty(R), np.empty(R)
    for r in range(R):
        las = LassoCV(cv=5, alphas=30, random_state=seed, max_iter=5000).fit(Xs[:, 1:, r], Y[:, r])
        b = np.concatenate([[las.intercept_], las.coef_])
        t1[r] = m1[:, r] @ b
        t0[r] = m0[:, r] @ b
        nsel[r] = (las.coef_ != 0).sum()
    return dict(tau1=t1, tau0=t0, nsel=nsel)
