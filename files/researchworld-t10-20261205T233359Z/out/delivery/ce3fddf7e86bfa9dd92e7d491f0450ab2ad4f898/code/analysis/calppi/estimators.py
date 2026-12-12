"""Interval constructions on top of the cross-fitted sufficient statistics.

All estimators here have the form  est = mean_L(psi) - lam' (cbar_L - cbar_U)  with control vector c and
plug-in variance  [Var_L(psi - lam'c)]/n + lam' Var_U(c) lam / N.  lam = 1 (PPI) or minimiser of the plug-in
variance (PPI++ power tuning; includes the (1+n/N) factor, hence pools f on L automatically).
"""
import numpy as np
from scipy import stats
from .kernels import cross_stats

CGRID = np.array([1.2816, 1.6449, 1.8, 1.96, 2.1, 2.3263, 2.5758, 3.0])  # critical values for matched-coverage
C95 = 1.959964


def combine(ML, SL, MU, SU, n, N, ctrl, lam="tuned", null_q=None):
    """ctrl in {'none','lin','cal','both'}; returns (est, se) arrays over the grid.
    null_q: for CDF-test inversion, replace Var(psi) by its value q(1-q) under the null F(t)=q (score-type studentisation)."""
    G = ML.shape[0]
    if null_q is not None:
        SL = SL.copy(); SL[:, 0, 0] = null_q * (1 - null_q)
    if ctrl == "none":
        return ML[:, 0].copy(), np.sqrt(SL[:, 0, 0] / n)
    Li = {"lin": [2], "cal": [1], "both": [1, 2]}[ctrl]
    Ui = {"lin": [1], "cal": [0], "both": [0, 1]}[ctrl]
    SLcc = SL[:, Li][:, :, Li]
    CL = SL[:, 0, Li]
    SUcc = SU[:, Ui][:, :, Ui]
    if lam == "tuned":
        A = SLcc + (n / N) * SUcc
        A = A + 1e-10 * np.eye(len(Li))[None] * (np.trace(A, axis1=1, axis2=2)[:, None, None] + 1e-30)
        lm = np.linalg.solve(A, CL[:, :, None])[:, :, 0]
    else:
        lm = np.ones((G, len(Li)))
    dm = ML[:, Li] - MU[:, Ui]
    est = ML[:, 0] - np.einsum("gi,gi->g", lm, dm)
    vL = SL[:, 0, 0] - 2 * np.einsum("gi,gi->g", lm, CL) + np.einsum("gi,gij,gj->g", lm, SLcc, lm)
    vU = np.einsum("gi,gij,gj->g", lm, SUcc, lm)
    var = np.maximum(vL, 0) / n + vU / N
    return est, np.sqrt(np.maximum(var, 1e-300))


def crossing_ci(grid, est, se, q, c):
    """Test-inversion CI for the quantile: accepted t where |est(t)-q| <= c*se(t); CI = [min, max] with the
    ends linearly interpolated between grid points. Returns lo, hi, clipped(bool)."""
    s = np.abs(est - q) / se - c
    ok = np.where(s <= 0)[0]
    if len(ok) == 0:
        i = int(np.argmin(s))
        return grid[i], grid[i], False
    i0, i1 = ok[0], ok[-1]
    clipped = (i0 == 0) or (i1 == len(grid) - 1)
    lo = grid[0] if i0 == 0 else grid[i0 - 1] + (grid[i0] - grid[i0 - 1]) * s[i0 - 1] / (s[i0 - 1] - s[i0])
    hi = grid[-1] if i1 == len(grid) - 1 else grid[i1] + (grid[i1 + 1] - grid[i1]) * (-s[i1]) / (s[i1 + 1] - s[i1])
    return lo, hi, clipped


def sort_and_stats(fL, YL, fU, K, grid, iso, is_mean, rng, x_of=None):
    """Sort L, U by x (= f or its bin index), cross-fit, return statistics."""
    n, N = len(fL), len(fU)
    xL, xU = (fL, fU) if x_of is None else (x_of(fL), x_of(fU))
    oL = np.argsort(xL, kind="stable")
    oU = np.argsort(xU, kind="stable")
    fold = rng.permutation(n) % K
    fold = fold[oL]
    # monotone direction: E[Y|f] increases with f if corr(Y,f)>=0 (decided on L); P(Y<=t|f) then decreases
    sgn = 1 if np.corrcoef(fL, YL)[0, 1] >= 0 or not np.isfinite(np.corrcoef(fL, YL)[0, 1]) else -1
    dirn = sgn if is_mean else -sgn
    return cross_stats(
        np.ascontiguousarray(xL[oL], dtype=np.float64), np.ascontiguousarray(fL[oL], dtype=np.float64),
        np.ascontiguousarray(YL[oL], dtype=np.float64),
        np.ascontiguousarray(xU[oU], dtype=np.float64), np.ascontiguousarray(fU[oU], dtype=np.float64),
        fold.astype(np.int64), K, np.ascontiguousarray(grid, dtype=np.float64), iso, is_mean, dirn)


def make_bins(fpool, B):
    """Bin edges from quantiles of the score on L u U (no labels used)."""
    e = np.unique(np.quantile(fpool, np.linspace(0, 1, B + 1)[1:-1]))
    return lambda f: np.searchsorted(e, f, side="right").astype(np.float64)


def strat_ppi(fL, YL, fU, grid, is_mean, B=10):
    """Post-stratified PPI (Fisch et al.-style): strata = score bins from L u U, shares from U.
    Returns est, se over the grid."""
    n, N = len(fL), len(fU)
    bins = make_bins(np.concatenate([fL, fU]), B)
    sL, sU = bins(fL).astype(int), bins(fU).astype(int)
    nb = max(sL.max(), sU.max()) + 1
    if is_mean:
        psi = YL[:, None]; bL = fL[:, None]; bU = fU[:, None]
    else:
        psi = (YL[:, None] <= grid[None]).astype(float); bL = (fL[:, None] <= grid[None]).astype(float)
        bU = (fU[:, None] <= grid[None]).astype(float)
    r = psi - bL
    G = r.shape[1]
    est = np.zeros(G)
    varL = np.zeros(G)
    rbar_s = np.zeros((nb, G))
    for s in range(nb):
        mL = sL == s
        ns = mL.sum()
        pi = (sU == s).mean()
        if pi == 0:
            continue
        if ns >= 1:
            rbar_s[s] = r[mL].mean(0)
        if ns >= 2:
            varL += pi**2 * r[mL].var(0, ddof=1) / ns
        elif ns == 1:  # unidentified within-stratum variance: pool variance of the whole sample
            varL += pi**2 * r.var(0, ddof=1) / 1
    est = bU.mean(0) + (np.bincount(sU, minlength=nb)[:, None] / N * rbar_s).sum(0)
    z = bU + rbar_s[sU]
    var = varL + z.var(0, ddof=1) / N
    return est, np.sqrt(np.maximum(var, 1e-300))


def astar(fL, YL, fU, grid, is_mean, nk=9, null_q=None, parts=False):
    """Arm A*: PPI++ (tuned lambda, pooled) with a richer *linear* control vector and no cross-fitting.
    Control basis b(f) = [f, f^2, 1{f<=k_j}, j=1..nk] (k_j = deciles of the pooled score; no labels used); for CDF values /
    quantiles the indicator 1{f<=t} at the evaluated threshold t is added per grid point. Returns est, se over the grid
    (for the mean a length-1 array)."""
    n, N = len(fL), len(fU)
    fp = np.concatenate([fL, fU])
    mu, sd = fp.mean(), fp.std() + 1e-300
    kn = np.unique(np.quantile(fp, np.linspace(0, 1, nk + 2)[1:-1]))

    def basis(f):
        z = (f - mu) / sd
        return np.column_stack([z, z * z] + [(f <= k).astype(float) for k in kn])
    BL, BU = basis(fL), basis(fU)
    if is_mean:
        psi = YL[:, None].astype(float)
        extraL = extraU = None
    else:
        psi = (YL[:, None] <= grid[None]).astype(float)
        extraL = (fL[:, None] <= grid[None]).astype(float)
        extraU = (fU[:, None] <= grid[None]).astype(float)
    G = psi.shape[1]
    d = BL.shape[1]
    D = d + (0 if is_mean else 1)
    bL_m, bU_m = BL.mean(0), BU.mean(0)
    BLc, BUc = BL - bL_m, BU - bU_m
    pc = psi - psi.mean(0)
    Sbb_L = BLc.T @ BLc / (n - 1)
    Sbb_U = BUc.T @ BUc / (N - 1)
    Cb = BLc.T @ pc / (n - 1)                                   # (d, G)
    Spp = (pc ** 2).sum(0) / (n - 1)
    if null_q is not None:
        Spp = np.full(G, null_q * (1 - null_q))
    SL = np.broadcast_to(Sbb_L, (G, d, d)).copy()
    SU = np.broadcast_to(Sbb_U, (G, d, d)).copy()
    CL = Cb.T.copy()                                            # (G, d)
    mL = np.broadcast_to(bL_m, (G, d)).copy()
    mU = np.broadcast_to(bU_m, (G, d)).copy()
    if not is_mean:
        eLc, eUc = extraL - extraL.mean(0), extraU - extraU.mean(0)
        sLe = (eLc ** 2).sum(0) / (n - 1)
        sUe = (eUc ** 2).sum(0) / (N - 1)
        cLe = eLc.T @ BLc / (n - 1)                             # (G, d)
        cUe = eUc.T @ BUc / (N - 1)
        cpe = (eLc * pc).sum(0) / (n - 1)
        SL = np.concatenate([np.concatenate([SL, cLe[:, :, None]], 2), np.concatenate([cLe, sLe[:, None]], 1)[:, None, :]], 1)
        SU = np.concatenate([np.concatenate([SU, cUe[:, :, None]], 2), np.concatenate([cUe, sUe[:, None]], 1)[:, None, :]], 1)
        CL = np.concatenate([CL, cpe[:, None]], 1)
        mL = np.concatenate([mL, extraL.mean(0)[:, None]], 1)
        mU = np.concatenate([mU, extraU.mean(0)[:, None]], 1)
    A = SL + (n / N) * SU
    A = A + 1e-9 * np.eye(D)[None] * (np.trace(A, axis1=1, axis2=2)[:, None, None] + 1e-30)
    lm = np.linalg.solve(A, CL[:, :, None])[:, :, 0]
    est = psi.mean(0) - np.einsum("gi,gi->g", lm, mL - mU)
    vL = Spp - 2 * np.einsum("gi,gi->g", lm, CL) + np.einsum("gi,gij,gj->g", lm, SL, lm)
    vU = np.einsum("gi,gij,gj->g", lm, SU, lm)
    if parts:  # (est, Var(psi), the rest of the L-variance, U-variance) so that null-variance versions are cheap
        return est, Spp, vL - Spp, vU
    return est, np.sqrt(np.maximum(np.maximum(vL, 0) / n + vU / N, 1e-300))
