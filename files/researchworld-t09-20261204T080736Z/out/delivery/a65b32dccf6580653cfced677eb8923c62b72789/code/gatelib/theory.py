"""Theory objects fixed before the confirmatory runs: leverage laws, closed-form bias, exact and pooled limits."""
import numpy as np
from scipy.stats import binom
from .designs import Exposure, corners
from .estimators import design_matrix, cbar_of, NEEDS2

def m_k(deg, k):
    d = deg[deg >= 1]; return float(np.mean(d ** -float(k)))

def L_frac(deg, p):
    """leverage law, fraction feature, linear truth, Bernoulli(p) (Brief rev. 3): [1 + 1/m1] / (p(1-p))."""
    return (1 + 1 / m_k(deg, 1)) / (p * (1 - p))

def L_count(deg, p):
    """count-feature law (Brief rev. 3, section C2)."""
    d = deg[deg >= 1]
    return 1 / (p * (1 - p)) + d.mean() ** 2 / (p * (1 - p) * d.mean() + p ** 2 * d.var())

def L_sat(p, v, d):
    """saturation form, equal degree d, shared cluster p with variance v across clusters (Brief rev. 3, C5)."""
    s = p * (1 - p); S = np.array([[s, v], [v, v + (s - v) / d]]); c = np.ones(2)
    return float(c @ np.linalg.solve(S, c))

def bias_quad_closed(deg, p, b):
    """GATE - estimate = b (1-2p)(1 - m2/m1)  (Brief rev. 3 proposition; fraction feature, quadratic g)."""
    return b * (1 - 2 * p) * (1 - m_k(deg, 2) / m_k(deg, 1))

def exact_limit_bern(inst, oc, name, p):
    """exact pooled-OLS limit of estimator `name` on the realised graph under Bernoulli(p) (assignment-averaged normal
    equations, enumerating z and the Binomial neighbour count of every degree class); returns (limit, GATE).
    Supports one-hop forms (2-hop truth: use pooled_limit)."""
    alpha = oc.baseline(inst); st = oc.stats(inst); deg = inst.deg.astype(int)
    k = None; Mtot = 0; btot = 0
    for dv in np.unique(deg):
        idx = np.where(deg == dv)[0]; nd = len(idx); asum = alpha[idx].sum()
        ks = np.arange(dv + 1); pk = binom.pmf(ks, dv, p)
        zz = np.repeat([0.0, 1.0], len(ks)); cc = np.tile(ks.astype(float), 2); pr = np.concatenate([(1 - p) * pk, p * pk])
        x = cc / dv if dv > 0 else np.zeros_like(cc)
        ex = Exposure.__new__(Exposure); ex.z, ex.c, ex.x, ex.x2 = zz, cc, x, None
        # a one-unit stand-in instance for features: degree-class constants
        phi = _class_features(name, inst, oc, ex, dv, idx)
        mu_sig = oc.tau * zz + oc.gamma * oc.shape_arr(st, x, cc, np.full_like(cc, dv), None)
        Mtot = Mtot + nd * (phi.T * pr) @ phi
        btot = btot + nd * (phi.T * pr) @ mu_sig + asum * (phi.T @ pr)
    beta = np.linalg.solve(Mtot, btot)
    cb = cbar_of_arrays(name, inst, oc)
    return float(cb @ beta), oc.gate(inst, corners(inst))

def _class_features(name, inst, oc, ex, dv, idx):
    """feature rows for a degree class; covariate columns are replaced by their class mean (their contrast is zero and
    for exact limits only supported when alpha does not depend on them -> use pooled_limit for *_cov)."""
    if name.endswith("_cov"): raise ValueError("use pooled_limit for covariate-adjusted estimators")
    iso = np.full(len(ex.z), 1.0 if dv == 0 else 0.0)
    base = [np.ones(len(ex.z)), ex.z] + ([iso] if inst.iso.any() else [])
    cols = {"reg_frac": [ex.x], "reg_count": [ex.c], "reg_poly2": [ex.x, ex.x ** 2], "reg_poly3": [ex.x, ex.x ** 2, ex.x ** 3],
            "reg_int": [ex.x, ex.z * ex.x]}
    if name == "oracle_form": cols[name] = [oc.shape_arr(oc.stats(inst), ex.x, ex.c, np.full_like(ex.c, dv))]
    if name == "oracle_exposure": cols[name] = [ex.c if oc.form == "countlin" else ex.x]
    return np.column_stack(base + cols[name])

def cbar_of_arrays(name, inst, oc):
    return cbar_of(name, inst, corners(inst, name in NEEDS2 and oc.form == "twohop"), oc)

def pooled_limit(inst, oc, name, design, K=200, seed=0, need2=False):
    """pooled-OLS limit over K assignments of noise-free outcomes (any design, any linear-in-features estimator)."""
    corn = corners(inst, need2); cb = cbar_of(name, inst, corn, oc); alpha = oc.baseline(inst)
    rng = np.random.default_rng([seed, 4242]); M = 0; b = 0
    for _ in range(K):
        ex = Exposure(inst, design.draw(inst.n, rng), need2)
        Phi = design_matrix(name, inst, ex, oc); mu = oc.mean(inst, ex, alpha)
        M = M + Phi.T @ Phi; b = b + Phi.T @ mu
    beta = np.linalg.solve(M, b)
    return float(cb @ beta), oc.gate(inst, corn)
