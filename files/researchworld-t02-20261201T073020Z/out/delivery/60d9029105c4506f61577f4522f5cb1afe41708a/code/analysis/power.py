"""Simulation-based power analysis for the width-edge tests.

Generative model (parameters are *inputs*, set from pilot fits; they are not results):
  real labels:    P(cell generalises within budget) = sigmoid((ln d - (a + beta ln n)) / w_e)
  random labels:  P(cell fits within budget)        = sigmoid((ln M(d) - ln n) / w_m),  ln M(d) = c + gamma ln d
Capacity account:  edge exponent beta = 1/gamma  (d_edge ∝ d_mem(n)); the P1 test statistic is  r = beta_hat * gamma_hat  (=1 under the account).
P2 test: CI of beta_hat vs the alternatives n^(1/2), n, (n log n -> ~1.2 over the range).
Fits are MLE (logistic), CIs from the simulated sampling SD (cross-checked by coverage of the true value).
"""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

def fit_logit(lnd, lnn, z, w_min=0.02, x0=None):
    """MLE of P(z)=sigmoid((lnd - a - b lnn)/w). z in {0,1} arrays (flattened)."""
    def nll(th):
        a, b, lw = th
        t = (lnd - a - b * lnn) / (np.exp(lw) + w_min)
        return np.sum(np.logaddexp(0, t) - z * t) + 1e-3 * lw ** 2   # tiny ridge on log w keeps separable data finite
    best = None
    for x in ([x0] if x0 is not None else []) + [[np.log(8), 0.5, np.log(0.3)], [np.log(30), 1.0, np.log(0.15)]]:
        r = minimize(nll, x, method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-6, maxiter=2000))
        if best is None or r.fun < best.fun: best = r
    return best.x[0], best.x[1], np.exp(best.x[2]) + w_min

def fit_cap(lnd, lnn, z, w_min=0.02):
    """random-label capacity: P(fit)=sigmoid((c + g lnd - lnn)/w). Returns (c, g, w)."""
    def nll(th):
        c, g, lw = th
        t = (c + g * lnd - lnn) / (np.exp(lw) + w_min)
        return np.sum(np.logaddexp(0, t) - z * t) + 1e-3 * lw ** 2
    best = None
    for x in ([6.0, 1.0, np.log(0.2)], [4.0, 1.5, np.log(0.1)], [8.0, 0.5, np.log(0.3)]):
        r = minimize(nll, x, method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-6, maxiter=3000))
        if best is None or r.fun < best.fun: best = r
    return best.x[0], best.x[1], np.exp(best.x[2]) + w_min

def simulate(lnd_grid, lnn_grid_real, S_real, lnd_grid_m, lnn_grid_m, S_m, a, beta, w_e, gamma_true, c, w_m, reps, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    LD, LN = np.meshgrid(lnd_grid, lnn_grid_real, indexing="ij")
    LDm, LNm = np.meshgrid(lnd_grid_m, lnn_grid_m, indexing="ij")
    pr = expit((LD - (a + beta * LN)) / w_e)
    pm = expit((c + gamma_true * LDm - LNm) / w_m)
    for _ in range(reps):
        zr = rng.random(pr.shape + (S_real,)) < pr[..., None]
        zm = rng.random(pm.shape + (S_m,)) < pm[..., None]
        rr = np.repeat(LD.ravel(), S_real); nn = np.repeat(LN.ravel(), S_real)
        a_h, b_h, w_h = fit_logit(rr, nn, zr.reshape(-1).astype(float))
        rm = np.repeat(LDm.ravel(), S_m); nm = np.repeat(LNm.ravel(), S_m)
        c_h, g_h, wm_h = fit_cap(rm, nm, zm.reshape(-1).astype(float))
        out.append((b_h, g_h, a_h, c_h, w_h, wm_h))   # columns: beta_hat, gamma_hat, a_hat, c_hat, w_e_hat, w_m_hat
    return np.array(out)

if __name__ == "__main__":
    pass
