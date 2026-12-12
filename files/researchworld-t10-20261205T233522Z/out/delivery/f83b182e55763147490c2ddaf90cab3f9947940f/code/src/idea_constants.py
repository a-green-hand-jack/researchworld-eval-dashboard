"""First-order constants of theory/derivations.md section 3, computed from a known law or a pool.

Everything is a weighted moment over nodes (quadrature nodes with weights, or the rows of a full
pool with weights 1/len): no tuning to simulated or realised interval results.

  constants(f, g, v, w, psi)
    f   (m,)   predictor values            g (m,) E[Y|Z]       v (m,) Var(Y|Z)
    w   (m,)   weights summing to 1        psi (m,q) non-constant sieve functions (include f)
  returns dict: rho, B, tau, kappa3, q_eff, beta, V_f, V_r, sigma2

Definitions (homoscedastic or not):
  sigma2 = E v;  beta = Cov(g,f)/V_f;  r = centred g - beta f_tilde (L2 residual of g on span{1,f})
  tau    = E[(v + r^2) f_tilde^2] / (sigma2 V_f)      kappa3 = E[r f_tilde^2]^2 / (sigma2 V_f^2)
  q_eff  = tr(S^-1 E[v psi_tilde psi_tilde']) / sigma2,  S = Cov(psi)
  (for homoscedastic v and g in the span of psi, q_eff = q)
Crossovers (units: n, relative variance to sigma2/n):
  n_star_crossfit(q_eff, r, K) = [q_eff (1+r/phi)/(1+r) - tau - 2 kappa3 r/(1+r)] / rho,  phi=(K-1)/K
  n_star_insample(q_eff, r)    = [q_eff - tau - 2 kappa3 r/(1+r)] / rho
"""
import numpy as np


def constants(f, g, v, w, psi):
    w = np.asarray(w, float) / np.sum(w)
    E = lambda a: np.sum(w * a)
    ft = f - E(f)
    Vf = E(ft**2)
    gt = g - E(g)
    beta = E(gt * ft) / Vf
    r = gt - beta * ft
    sigma2 = E(v)
    Vr = E(r**2)
    psit = psi - (w[:, None] * psi).sum(0)
    S = (w[:, None, None] * psit[:, :, None] * psit[:, None, :]).sum(0)
    Sv = (w[:, None, None] * v[:, None, None] * psit[:, :, None] * psit[:, None, :]).sum(0)
    q_eff = np.trace(np.linalg.solve(S, Sv)) / sigma2
    return dict(rho=Vr / sigma2, B=beta**2 * Vf / sigma2, tau=E((v + r**2) * ft**2) / (sigma2 * Vf),
                kappa3=E(r * ft**2) ** 2 / (sigma2 * Vf**2), q_eff=q_eff, beta=beta, V_f=Vf, V_r=Vr, sigma2=sigma2)


def n_star_crossfit(c, r, K):
    phi = (K - 1) / K
    return (c["q_eff"] * (1 + r / phi) / (1 + r) - c["tau"] - 2 * c["kappa3"] * r / (1 + r)) / c["rho"]


def n_star_insample(c, r):
    return (c["q_eff"] - c["tau"] - 2 * c["kappa3"] * r / (1 + r)) / c["rho"]


def clip_gap(V_f, sigma2, beta, r, lam=1.0):
    """Extra variance of PPI++ at fixed lam (e.g. the clip, lam=1 or 0) over the optimum
    lam*=beta r/(1+r), in units of sigma2/n: (V_f/sigma2)(1+r)/r (lam-lam*)^2. Exactly additive to rho r/(1+r)."""
    lam_star = beta * r / (1 + r)
    return V_f / sigma2 * (1 + r) / r * (lam - lam_star) ** 2


if __name__ == "__main__":
    # the design of check_sieve_cost.py: f ~ U(-sqrt3, sqrt3), orthonormal Legendre, g = .6 P1 + sqrt(.5) P2
    x, wt = np.polynomial.legendre.leggauss(200)
    t = x
    w = wt / 2
    f = np.sqrt(3) * t
    P = [np.sqrt(3) * t, np.sqrt(5) * (3 * t**2 - 1) / 2, np.sqrt(7) * (5 * t**3 - 3 * t) / 2,
         np.sqrt(9) * (35 * t**4 - 30 * t**2 + 3) / 8]
    g = 0.6 * P[0] + np.sqrt(0.5) * P[1]
    for q in (2, 3, 4):
        c = constants(f, g, np.ones_like(f), w, np.stack(P[:q], 1))
        print(q, {k: round(float(x), 4) for k, x in c.items()})
        for r in (1, 4):
            print("   r=%d  n*_crossfit(K=5)=%.1f  n*_insample=%.1f" % (r, n_star_crossfit(c, r, 5), n_star_insample(c, r)))
