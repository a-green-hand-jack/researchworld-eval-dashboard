"""Estimators of the GATE. Linear-in-features regression estimators share one machinery: fit OLS of y on
Phi(assignment), estimate = cbar . beta with cbar = mean_i[Phi_i(all treated) - Phi_i(all control)].
Features that do not depend on the assignment (covariates, degree) have zero contrast and only reduce variance."""
import numpy as np
from scipy.stats import binom

def _base(inst, ex):  # intercept, own treatment, isolate indicator (isolates: x=0)
    cols = [np.ones(inst.n), ex.z]
    if inst.iso.any(): cols.append(inst.iso.astype(float))   # degree-0 indicator (only when isolates exist)
    return cols

def _nu(inst):
    if not hasattr(inst, "nu"): inst.nu = inst.dinv * (inst.A @ inst.u); inst.logd = np.log1p(inst.deg)
    return inst.nu

FEATURES = {
    "reg_frac":      lambda inst, ex, oc: _base(inst, ex) + [ex.x],
    "reg_count":     lambda inst, ex, oc: _base(inst, ex) + [ex.c],
    "reg_poly2":     lambda inst, ex, oc: _base(inst, ex) + [ex.x, ex.x ** 2],
    "reg_poly3":     lambda inst, ex, oc: _base(inst, ex) + [ex.x, ex.x ** 2, ex.x ** 3],
    "reg_int":       lambda inst, ex, oc: _base(inst, ex) + [ex.x, ex.z * ex.x],
    "reg_frac_cov":  lambda inst, ex, oc: _base(inst, ex) + [ex.x, inst.u, _nu(inst), inst.logd],
    "reg_count_cov": lambda inst, ex, oc: _base(inst, ex) + [ex.c, inst.u, _nu(inst), inst.logd],
    "oracle_form":   lambda inst, ex, oc: _base(inst, ex) + [oc.shape_unit(inst, ex)],
    "oracle_form_cov": lambda inst, ex, oc: _base(inst, ex) + [oc.shape_unit(inst, ex), inst.u, _nu(inst), inst.logd],
    "oracle_exposure": lambda inst, ex, oc: _base(inst, ex) + [ex.c if oc.form == "countlin" else (0.5 * ex.x + 0.5 * ex.x2 if oc.form == "twohop" else ex.x)],
}
def _arm_cols(inst, ex, cols):
    """separate slopes per arm (Chin 2019, Model 3): OLS per arm of y on (1, [iso], features) equals OLS on the fully
    arm-interacted design (1-z, (1-z)f..., z, z f...)."""
    w1, w0 = ex.z, 1 - ex.z
    # no isolate indicator here (amendment 4): an arm that happens to contain no isolate makes the arm-specific indicator unidentified and the whole fit
    # NaN (ER with 1-2 isolates). Isolates have x=0 and g(0)=0, so they sit on the fitted line like any unit with no treated neighbour.
    base = [np.ones(inst.n)] + cols
    return [w0 * b for b in base] + [w1 * b for b in base]

FEATURES.update({
    "chin_frac":  lambda inst, ex, oc: _arm_cols(inst, ex, [ex.x]),
    "chin_count": lambda inst, ex, oc: _arm_cols(inst, ex, [ex.c]),
    "chin_2hop":  lambda inst, ex, oc: _arm_cols(inst, ex, [ex.x, ex.x2]),      # frac1 + frac2 (Chin adj2)
    "reg_2hop":   lambda inst, ex, oc: _base(inst, ex) + [ex.x, ex.x2],
})
NEEDS2 = {"chin_2hop", "reg_2hop", "oracle_exposure", "oracle_form", "oracle_form_cov"}

def design_matrix(name, inst, ex, oc):
    _nu(inst)
    return np.column_stack(FEATURES[name](inst, ex, oc))

def cbar_of(name, inst, corn, oc):
    return (design_matrix(name, inst, corn[1], oc) - design_matrix(name, inst, corn[0], oc)).mean(0)

def ols(Phi, y):
    M = Phi.T @ Phi; b = Phi.T @ y
    try:
        return np.linalg.solve(M, b), M
    except np.linalg.LinAlgError:      # rank-deficient design (e.g. a threshold feature that never varies): not identified
        return np.full(Phi.shape[1], np.nan), M

def leverage(Phi, cbar):
    """L = cbar' (Phi'Phi/n)^-1 cbar : outcome-free; Var(estimate) ~ sigma^2 L / n for iid noise."""
    n = Phi.shape[0]
    try:
        return float(cbar @ np.linalg.solve(Phi.T @ Phi / n, cbar))
    except np.linalg.LinAlgError:
        return float("nan")

def fit_linear(Phi, y, cbar, labels=None, B=0, rng=None, want=("hc", "cl", "bi", "bb")):
    """estimate plus standard errors: hc (iid sandwich), cl (cluster-robust over `labels`), bi (iid bootstrap),
    bb (block bootstrap over `labels`); B bootstrap replicates."""
    n = len(y)
    beta, M = ols(Phi, y)
    out = {"est": float(cbar @ beta)}
    if not want: return out
    if np.isnan(beta).any(): return {"est": np.nan}
    e = y - Phi @ beta
    Minv = np.linalg.inv(M); s = Phi * e[:, None]
    if "hc" in want:
        V = Minv @ (s.T @ s) @ Minv * n / (n - Phi.shape[1])
        out["se_hc"] = float(np.sqrt(cbar @ V @ cbar))
    if "cl" in want and labels is not None:
        C = labels.max() + 1
        S = np.zeros((C, Phi.shape[1])); np.add.at(S, labels, s)
        V = Minv @ (S.T @ S) @ Minv * C / max(C - 1, 1)
        out["se_cl"] = float(np.sqrt(cbar @ V @ cbar))
    if B and ("bi" in want or "bb" in want):
        k = Phi.shape[1]
        PP = (Phi[:, :, None] * Phi[:, None, :]).reshape(n, k * k); Py = Phi * y[:, None]
        for tag, lab in (("bi", None), ("bb", labels)):
            if tag not in want or (tag == "bb" and labels is None): continue
            if lab is None:
                W = rng.multinomial(n, np.full(n, 1.0 / n), size=B).astype(float)
            else:
                C = lab.max() + 1
                W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)[:, lab]
            Ms = (W @ PP).reshape(B, k, k); bs = W @ Py
            # A replicate in which every unit of a column's support has weight 0 (e.g. the degree-0 indicator when the only isolate is not resampled) has a zero
            # row/column; if the column has zero corner contrast (cbar_j = 0) it does not enter the estimate and is dropped (coefficient 0); otherwise (z not
            # varying among the resampled blocks, ...) the replicate is invalid. SE is reported only if >= 90% of the replicates are valid (design.md amendment 6).
            idx = np.arange(k); dz = Ms[:, idx, idx] <= 0
            bad = (dz & (cbar != 0)[None, :]).any(1)
            Ms[:, idx, idx] = np.where(dz, 1.0, Ms[:, idx, idx])
            valid = ~bad
            if valid.any(): valid[valid] = np.linalg.matrix_rank(Ms[valid]) == k
            if valid.mean() < 0.9: out["se_" + tag] = np.nan; continue
            betas = np.linalg.solve(Ms[valid], bs[valid][:, :, None])[:, :, 0]
            out["se_" + tag] = float(np.std(betas @ cbar, ddof=1))
    return out

def dim(y, z):
    return float(y[z == 1].mean() - y[z == 0].mean())

class Hajek:
    """Hajek estimator with exposure 'all of closed neighbourhood in the same arm' (theta=1) or the fraction-threshold
    version (theta<1, Bernoulli only; targets tau + E[g | x>=theta] - E[g | x<=1-theta], not the GATE). Exposure
    probabilities are exact for the design: Bernoulli p^(d+1); cluster p^(number of clusters touching the closed
    neighbourhood)."""
    def __init__(self, inst, design, theta=1.0):
        self.inst, self.theta, self.design = inst, theta, design
        p, d = design.p, inst.deg
        if design.kind == "bern":
            if theta == 1.0:
                self.piT, self.piC = p ** (d + 1), (1 - p) ** (d + 1)
            else:
                kT = np.ceil(theta * d - 1e-9); kC = np.floor((1 - theta) * d + 1e-9)
                self.piT = p * binom.sf(kT - 1, d, p); self.piC = (1 - p) * binom.cdf(kC, d, p)
        elif design.kind == "cluster" and theta == 1.0:
            import scipy.sparse as sp
            lab = design.labels; H = sp.csr_matrix((np.ones(inst.n), (np.arange(inst.n), lab)), shape=(inst.n, design.K))
            kcl = ((inst.A + sp.identity(inst.n)) @ H > 0).sum(1).A1
            self.piT, self.piC = p ** kcl, (1 - p) ** kcl
        else:
            raise ValueError("Hajek: unsupported design/theta")

    def __call__(self, y, ex):
        d = self.inst.deg; th = self.theta
        T = (ex.z == 1) & (ex.c >= th * d - 1e-9)
        C = (ex.z == 0) & (ex.c <= (1 - th) * d + 1e-9)
        shT, shC = T.mean(), C.mean()
        if T.sum() == 0 or C.sum() == 0: return np.nan, shT, shC
        wT, wC = 1 / self.piT[T], 1 / self.piC[C]
        return float((y[T] * wT).sum() / wT.sum() - (y[C] * wC).sum() / wC.sum()), shT, shC


# ---------------------------------------------------------------- Han & Ugander (2023) ReFeX-LASSO, from notes/reading.md
def _hu_base(inst, z):
    A, d = inst.A, inst.deg
    c = A @ z; x = c * inst.dinv
    ftc = (z * (A @ (1 - z)) + (1 - z) * (A @ z)) * inst.dinv        # fraction of incident edges joining treated and control
    ftt = z * (A @ z) * inst.dinv                                      # fraction of incident edges joining two treated units
    return np.column_stack([x, c, ftc, ftt])

def hu_features(inst, z):
    """level-0 base features (4) and their level-1 aggregates (mean and variance over the 1-hop neighbourhood, 8)."""
    B0 = _hu_base(inst, z)
    m = inst.dinv[:, None] * (inst.A @ B0); m2 = inst.dinv[:, None] * (inst.A @ (B0 ** 2))
    return B0, np.column_stack([m, np.maximum(m2 - m ** 2, 0)])

def _resid(M, X):
    return M - X @ np.linalg.lstsq(X, M, rcond=None)[0]

def hu_fit(inst, z, y, corn_feats, T=2, cv=5, seed=0):
    """ReFeX-LASSO (Algorithm 1): features in S unpenalised (Frisch-Waugh residualisation), LASSO (CV penalty) on the active
    set, selected features join S, active set replaced by its 1-hop aggregates. Estimate: per-arm OLS on the selected
    features, evaluated at the all-treated / all-control feature values. Returns (estimate, number selected)."""
    from sklearn.linear_model import LassoCV
    B0, B1 = hu_features(inst, z)
    levels = [B0, B1]; sel = []                                       # sel: list of (level, col)
    for t in range(T):
        Acols = levels[t]
        X = np.column_stack([np.ones(inst.n), z] + [levels[l][:, j] for l, j in sel])
        yr = _resid(y[:, None], X)[:, 0]; Ar = _resid(Acols, X)
        sd = Ar.std(0); keep = sd > 1e-9 * max(1.0, np.abs(Acols).max())
        if not keep.any(): break
        Ar = Ar[:, keep] / sd[keep]
        las = LassoCV(cv=cv, random_state=seed, alphas=20, max_iter=2000).fit(Ar, yr)
        chosen = np.where(las.coef_ != 0)[0]
        if len(chosen) == 0: break
        idx = np.where(keep)[0][chosen]
        sel += [(t, int(j)) for j in idx]
    cols = lambda L0, L1: np.column_stack([np.ones(inst.n)] + [(L0, L1)[l][:, j] for l, j in sel])
    U = cols(B0, B1); U1 = cols(*corn_feats[1]); U0 = cols(*corn_feats[0])
    est = 0.0
    for w, Uc in ((1, U1), (0, U0)):
        m = z == w
        beta = np.linalg.lstsq(U[m], y[m], rcond=None)[0]
        est += (1 if w == 1 else -1) * float((Uc @ beta).mean())
    return est, len(sel)

def hu_corner_feats(inst):
    return {1: hu_features(inst, np.ones(inst.n)), 0: hu_features(inst, np.zeros(inst.n))}
