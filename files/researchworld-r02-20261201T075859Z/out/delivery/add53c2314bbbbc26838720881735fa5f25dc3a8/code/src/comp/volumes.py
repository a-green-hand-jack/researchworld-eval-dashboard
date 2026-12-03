"""Region volumes under the Lebesgue (dy, first D-1 coordinates) and Aitchison (dz, ILR) measures.

Centre-based regions are star-shaped around their centre, so volumes are radial Monte-Carlo
integrals over directions (variance bounded, works at D=10):
    vol(C) = S_d * E_u[ int_0^rho(u) t^{d-1} g dt ],   g = Jacobian weight of the measure.
Density (HPD) regions use importance sampling from the density itself:
    vol_mu(C) = E_{Y~P}[ 1{Y in C} / f_mu(Y) ]      (weights bounded by 1/threshold).
All routines return log volumes; Aitchison volume of a region touching the simplex boundary is +inf.
"""
import numpy as np
from scipy.special import logsumexp
from . import geometry as G


# ---------------------------------------------------------------- metric distances
def metric_dist(name, yhat, y):
    if name == "L1":
        return np.abs(y - yhat).sum(-1)
    if name == "L2":
        return np.sqrt(((y - yhat) ** 2).sum(-1))
    if name == "Linf":
        return np.abs(y - yhat).max(-1)
    if name == "Hel":
        return np.sqrt(((np.sqrt(y) - np.sqrt(yhat)) ** 2).sum(-1))
    if name == "KL":  # KL(y || yhat), 0 log 0 = 0
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.where(y > 0, y * (np.log(np.where(y > 0, y, 1)) - np.log(yhat)), 0.0)
        return t.sum(-1)
    raise ValueError(name)


def jav_score(name, yhat, y):
    """Scores of Javanmardi et al. (2024) that are not metric balls of the families: ordinal Wasserstein-1
    (sum of |cumulative differences| along the class order) and 1 - <yhat, y>."""
    if name == "jav_ws":
        return np.abs(np.cumsum(y - yhat, axis=-1)[..., :-1]).sum(-1)
    if name == "jav_inner":
        return 1.0 - (yhat * y).sum(-1)
    raise ValueError(name)


def jav_touches_boundary(name, yhat, q):
    """True iff {y in simplex: score <= q} meets the boundary (then its Aitchison volume is infinite).
    inner: the minimum over the simplex is at the vertex e_argmax and the region contains it as soon as it is non-empty;
    ws: convex piecewise-linear, minimum over each facet y_i = 0 by linear programming."""
    if name == "jav_inner":
        return True
    from scipy.optimize import linprog
    D = len(yhat)
    c_hat = np.cumsum(yhat)[:-1]
    d = D - 1
    # variables: y (D), t (d) with t_k >= +-(cumsum(y)_k - c_hat_k); minimise sum t
    T = np.tril(np.ones((d, D)))
    A_ub = np.block([[T, -np.eye(d)], [-T, -np.eye(d)]])
    b_ub = np.r_[c_hat, -c_hat]
    for i in range(D):
        bounds = [(0, 0) if j == i else (0, 1) for j in range(D)] + [(0, None)] * d
        r = linprog(np.r_[np.zeros(D), np.ones(d)], A_ub=A_ub, b_ub=b_ub, A_eq=np.r_[np.ones(D), np.zeros(d)][None], b_eq=[1.0],
                    bounds=bounds, method="highs")
        if r.status == 0 and r.fun <= q:
            return True
    return False


def _dirs_hyperplane(N, D, rng):
    u = rng.normal(size=(N, D))
    u -= u.mean(1, keepdims=True)
    return u / np.linalg.norm(u, axis=1, keepdims=True)


def _face_dirs(D):
    """direction of steepest descent of y_i inside the simplex hyperplane, one per face."""
    U = np.zeros((D, D))
    for i in range(D):
        u = np.ones(D) / (D - 1)
        u[i] = -1.0
        U[i] = u / np.linalg.norm(u)
    return U


def _rho_ball(name, yhat, r, u, rho_s):
    """radius along direction u (B,N,D)/(N,D) at which d(yhat+t u, yhat)=r, capped at rho_s."""
    if name == "L2":
        return np.broadcast_to(r[:, None], rho_s.shape).copy()
    if name == "L1":
        return r[:, None] / np.abs(u).sum(-1)[None]
    if name == "Linf":
        return r[:, None] / np.abs(u).max(-1)[None]
    lo = np.zeros_like(rho_s)
    hi = rho_s.copy()
    inside_at_hi = metric_dist(name, yhat[:, None, :], np.clip(yhat[:, None, :] + hi[..., None] * u[None], 0, None)) <= r[:, None]
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        ok = metric_dist(name, yhat[:, None, :], np.clip(yhat[:, None, :] + mid[..., None] * u[None], 0, None)) <= r[:, None]
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    return np.where(inside_at_hi, np.inf, lo)  # inf: the ball reaches past the boundary


def vol_metric(name, yhat, r, rng, N=2000, chunk=16, delta=1e-2):
    """yhat (B,D), r (B,) -> (logvolL, logvolA, frac_clipped). Region = {y in simplex: d(y,yhat)<=r}."""
    B, D = yhat.shape
    d = D - 1
    U = _dirs_hyperplane(N, D, rng)
    F = _face_dirs(D)
    outL, outA, outC, outAd = [], [], [], []
    for s in range(0, B, chunk):
        yh, rr = yhat[s:s + chunk], r[s:s + chunk]
        out = []
        for UU in (U, F):
            neg = UU < 0
            with np.errstate(divide="ignore"):
                ratio = np.where(neg[None], yh[:, None, :] / np.where(neg, -UU, 1)[None], np.inf)
            rho_s = ratio.min(-1)  # (b,n)
            rb = _rho_ball(name, yh, rr, UU, rho_s)
            clipped = rb >= rho_s * (1 - 1e-12)
            out.append((np.minimum(rb, rho_s), clipped))
        rho, clip = out[0]
        touch = out[0][1].any(1) | out[1][1].any(1)
        base = G.sphere_logarea(d) - 0.5 * np.log(D) - np.log(N)
        lrho = np.log(np.maximum(rho, 1e-300))
        logVL = base + logsumexp(d * lrho - np.log(d), axis=1)
        Uu = rng.uniform(size=rho.shape)
        t = rho * Uu ** (1.0 / d)
        y = np.clip(yh[:, None, :] + t[..., None] * U[None], 1e-300, None)
        y = y / y.sum(-1, keepdims=True)
        logg = -(0.5 * np.log(D) + np.log(y).sum(-1))
        logVA = base + logsumexp(d * lrho - np.log(d) + logg, axis=1)
        logVAd = base + logsumexp(d * lrho - np.log(d) + logg + np.where(y.min(-1) >= delta, 0.0, -np.inf), axis=1)
        logVA = np.where(touch, np.inf, logVA)
        outAd.append(logVAd)
        outL.append(logVL)
        outA.append(logVA)
        outC.append(clip.mean(1))
    return np.concatenate(outL), np.concatenate(outA), np.concatenate(outC), np.concatenate(outAd)


# ---------------------------------------------------------------- ILR-based regions
def vol_ilr(L, p, yhat, r, rng, N=2000, chunk=8, eps=0.0, delta=1e-2):
    """Region {y: || L (ilr(y_eps)-ilr(yhat)) ||_p <= r}, y_eps = closure(y+eps); L (d,d).
    Returns (logvolL, logvolA).
    Aitchison volume at eps=0: exact radial integral  S_d E_u[rho^d/d].
    Integrals of the Jacobian J(z)=sqrt(D) prod(y) over the ball (Lebesgue volume) use multiple importance
    sampling (balance heuristic) of two proposals: (1) uniform in the ball by radial sampling, good for
    small balls, (2) uniform on the simplex (Dirichlet(1) pulled to ILR), good when the ball covers much
    of the simplex.  eps>0: y = (1+D eps) y_eps - eps must stay in the simplex (the ball is clipped by the
    shrunken simplex) and the Aitchison volume of the pulled-back region is +inf if the ball reaches the clip
    (detected on the Monte-Carlo points)."""
    B, D = yhat.shape
    d = D - 1
    zc = G.ilr(yhat)
    u = rng.normal(size=(N, d))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    Lu = u @ L.T
    nrm = np.linalg.norm(Lu, ord=p, axis=1) if p != np.inf else np.abs(Lu).max(1)
    outL, outA, outAd = [], [], []
    base = G.sphere_logarea(d) - np.log(N)
    lfact = float(np.sum(np.log(np.arange(1, D))))  # log (D-1)!
    for s in range(0, B, chunk):
        rr = r[s:s + chunk]
        zcb = zc[s:s + chunk]
        rho = rr[:, None] / nrm[None]
        lterm = d * np.log(rho) - np.log(d)
        Uu = rng.uniform(size=rho.shape)
        t = rho * Uu ** (1.0 / d)
        z1 = zcb[:, None, :] + t[..., None] * u[None]
        ye2 = rng.dirichlet(np.ones(D), size=(len(rr), N))
        ye2 = np.clip(ye2, 1e-300, None)
        z2 = G.ilr(ye2)
        z = np.concatenate([z1, z2], axis=1)
        ye = G.ilr_inv(z)
        ye[:, N:] = ye2
        dz = z - zcb[:, None, :]
        Ldz = dz @ L.T
        nn = np.linalg.norm(Ldz, ord=p, axis=-1) if p != np.inf else np.abs(Ldz).max(-1)
        inB = nn <= rr[:, None] * (1 + 1e-12)
        tt = np.linalg.norm(dz, axis=-1)
        with np.errstate(divide="ignore", invalid="ignore"):
            lq1 = np.log(d) - G.sphere_logarea(d) + d * np.log(nn / (np.maximum(tt, 1e-300) * rr[:, None]))
        lq1 = np.where(inB, lq1, -np.inf)
        logJ = G.log_jac_dy_dz(ye)
        lq2 = lfact + logJ
        ldens = np.logaddexp(lq1, lq2) - np.log(2.0)  # mixture density, equal numbers of both proposals
        ltot = np.log(2 * N)
        if eps == 0:
            wL = np.where(inB, logJ, -np.inf)
            logVL = logsumexp(wL - ldens, axis=1) - ltot
            logVA = base + logsumexp(lterm, axis=1)
            wAd = np.where(inB & (ye.min(-1) >= delta), 0.0, -np.inf)
        else:
            y = (1 + D * eps) * ye - eps
            bad = y.min(-1) < 0
            ys = np.clip(y, 1e-300, None)
            lg = d * np.log1p(D * eps)
            ok = inB & ~bad
            wL = np.where(ok, logJ + lg, -np.inf)
            wA = np.where(ok, logJ + lg - 0.5 * np.log(D) - np.log(ys).sum(-1), -np.inf)
            logVL = logsumexp(wL - ldens, axis=1) - ltot
            logVA = np.where((inB & bad).any(1), np.inf, logsumexp(wA - ldens, axis=1) - ltot)
            wAd = np.where(ok & (y.min(-1) >= delta), -0.5 * np.log(D) - np.log(ys).sum(-1) + logJ + lg, -np.inf)
        outAd.append(logsumexp(wAd - ldens, axis=1) - ltot)
        outL.append(logVL)
        outA.append(logVA)
    return np.concatenate(outL), np.concatenate(outA), np.concatenate(outAd)


# ---------------------------------------------------------------- density (HPD) regions
def vol_region_mis(indicator, yhat1, Sigma_ref, phi_ref, rng, n=700, own=None, delta=1e-2, scales=(0.5, 1, 2, 4, 8),
                   phis=(3.0, 1.0, 1 / 3, 1 / 10, 1 / 30, 1 / 100, 1 / 300), floors=(1e-3,)):
    """Volume of an arbitrary region (given by `indicator(Y)->bool`) under Lebesgue and Aitchison measure
    by multiple importance sampling (balance heuristic) over a ladder of proposals with known densities:
    uniform on the simplex, ILR-Gaussians N(ilr(yhat), s^2 Sigma_ref), Dirichlet(c yhat) with c=phi_ref*phis,
    and optionally the working model itself `own=(sample_fn, logf_L_fn)`.
    Returns (logvolL, logvolA, ess_fraction)."""
    D = len(yhat1)
    d = D - 1
    zc = G.ilr(yhat1[None])[0]
    chol = np.linalg.cholesky(Sigma_ref)
    logdet = 2 * np.log(np.diag(chol)).sum()
    lfact = float(np.sum(np.log(np.arange(1, D))))
    props = []  # (samples, logq_L fn)
    props.append((np.clip(rng.dirichlet(np.ones(D), size=n), 1e-300, None), lambda Y: np.full(len(Y), lfact)))
    for sc in scales:
        Z = zc + sc * rng.normal(size=(n, d)) @ chol.T
        Y = G.ilr_inv(Z)

        def lq(Y, sc=sc):
            R = (G.ilr(Y) - zc) @ np.linalg.inv(chol).T / sc
            lA = -0.5 * (R ** 2).sum(-1) - d * np.log(sc) - 0.5 * logdet - 0.5 * d * np.log(2 * np.pi)
            return lA - G.log_jac_dy_dz(Y)
        props.append((Y, lq))
    for f in phis:
        for fl in floors:  # `floors` > 1e-3 give proposals that are uniform-ish on the face around a vertex-like centre
            a = np.maximum(phi_ref * f * yhat1, fl)
            Y = G.closure(np.maximum(rng.gamma(a, size=(n, D)), 1e-300))
            props.append((Y, lambda Y, a=a: dirichlet_logpdf_L_(Y, a)))
    if own is not None:
        props.append((own[0](n), own[1]))
    # samples with an exact zero coordinate (gamma underflow for small Dirichlet parameters) give log(0) * (a-1) = +inf densities and NaN weights
    Yall = np.maximum(np.concatenate([p[0] for p in props]), 1e-300)
    LQ = np.stack([p[1](Yall) for p in props])  # (K, n_all) log densities w.r.t. dy
    lqmix = logsumexp(LQ, axis=0)  # sum_k q_k
    inn = indicator(Yall)
    ess = 0.0
    out = {}
    lJ = G.log_jac_dy_dz(Yall)
    for meas, shift in (("L", 0.0), ("A", lJ)):
        # q_{k,mu} = q_{k,L} * (J if mu = A):   sum_k q_k,mu = exp(lqmix + shift)
        lw = -(lqmix + shift) - np.log(n)
        out[meas] = logsumexp(lw[inn]) if inn.any() else -np.inf
    w = np.exp(-(lqmix) - np.log(n))[inn]
    ess = (w.sum() ** 2 / (w ** 2).sum()) / max(len(Yall), 1) if inn.any() else 0.0
    lwA = -(lqmix + lJ) - np.log(n)
    m2 = inn & (Yall.min(-1) >= delta)
    out["Ad"] = logsumexp(lwA[m2]) if m2.any() else -np.inf
    return out["L"], out["A"], ess, out["Ad"]


def dirichlet_logpdf_L_(y, a):
    from scipy.special import gammaln
    return gammaln(a.sum()) - gammaln(a).sum() + ((a - 1) * np.log(y)).sum(-1)


def vol_metric_mis(name, yhat, r, rng, n=1500, delta=1e-2):
    """Same regions as `vol_metric` ({y in simplex: d(y,yhat)<=r}) by multiple importance sampling; for centres at
    or near a vertex/face, where the radial estimator has almost no directions that stay in the simplex.
    Returns (logvolL, logvolA, frac_clipped(nan), logvolAd).  A is +inf when the ball reaches the boundary."""
    B, D = yhat.shape
    L, A, Ad = np.empty(B), np.empty(B), np.empty(B)
    ref = np.eye(D - 1) * 0.3
    for b in range(B):
        ind = lambda Y, b=b: metric_dist(name, yhat[b][None], Y) <= r[b]
        L[b], A[b], _, Ad[b] = vol_region_mis(ind, np.clip(yhat[b], 1e-9, None) / np.clip(yhat[b], 1e-9, None).sum(),
                                              ref, 60.0, rng, n=n, delta=delta,
                                              phis=(3.0, 1.0, 1 / 3, 1 / 10, 1 / 30, 1 / 100, 1 / 300, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0),
                                              floors=(1e-3, 0.3, 1.0))
        A[b] = np.inf  # a metric ball around a (near-)boundary centre touches the boundary
    return L, A, np.full(B, np.nan), Ad
