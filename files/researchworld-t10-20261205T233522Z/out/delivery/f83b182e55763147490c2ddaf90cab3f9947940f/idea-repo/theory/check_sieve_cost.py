"""Monte Carlo check of the first-order variance formulas in theory/derivations.md.

Synthetic: f ~ U(-sqrt3, sqrt3) (unit variance, bounded design), Y = g(f) + eps, eps ~ N(0, sigma2),
g = 0.6 P1(f) + sqrt(0.5) P2(f) in the orthonormal Legendre basis P_j (so beta=0.6, V_r=0.5). Homoscedastic.
(A Gaussian f with a raw Hermite sieve of degree >=3 gave costs several times the first-order formula at
n<=100: heavy-tailed leverage, a second-order effect; see derivations.md.)
Compares the simulated variance of (i) PPI++ with estimated lambda, (ii) the cross-fitted pooled
least-squares-sieve estimator with q non-constant polynomial terms, with the formulas:
  rel_PPI++   = 1 + rho + B/(1+r) + (1+rho) r/((1+r) n)
  rel_sieve   = 1 + (rho+B)/(1+r) + q kappa/n,   kappa = r(1+r/phi)/(1+r)^2,  phi=(K-1)/K
(relative to sigma2/n). Usage: check_sieve_cost.py reps seed
"""
import sys
import numpy as np

reps, seed = int(sys.argv[1]), int(sys.argv[2])
rng = np.random.default_rng(seed)
sigma2 = 1.0



def he(f, q):  # orthonormal Legendre basis on U(-sqrt3, sqrt3), q non-constant terms
    t = f / np.sqrt(3)
    cols = [np.sqrt(3) * t, np.sqrt(5) * (3 * t**2 - 1) / 2, np.sqrt(7) * (5 * t**3 - 3 * t) / 2,
            np.sqrt(9) * (35 * t**4 - 30 * t**2 + 3) / 8]
    return np.stack(cols[:q], axis=1)


def g(f):
    return 0.6 * he(f, 2)[:, 0] + np.sqrt(0.5) * he(f, 2)[:, 1]


Vr, B = 0.5, 0.36 / sigma2
rho = Vr / sigma2


def one(n, N, q, K):
    f = rng.uniform(-np.sqrt(3), np.sqrt(3), n + N)
    y = g(f[:n]) + rng.standard_normal(n) * np.sqrt(sigma2)
    fl, fu = f[:n], f[n:]
    # PPI++ with estimated lambda
    cov = np.cov(y, fl)[0, 1]
    lam = cov / np.var(f, ddof=1) / (1 + n / N)
    ppi = np.mean(y - lam * fl) + lam * fu.mean()
    # cross-fitted pooled sieve: fold models, unlabeled rows use the average of fold models
    idx = rng.permutation(n)
    folds = np.array_split(idx, K)
    Xl = np.column_stack([np.ones(n), he(fl, q)])
    Xu = np.column_stack([np.ones(N), he(fu, q)])
    gl = np.empty(n)
    gu = np.zeros(N)
    for k in range(K):
        tr = np.setdiff1d(idx, folds[k])
        gam = np.linalg.lstsq(Xl[tr], y[tr], rcond=None)[0]
        gl[folds[k]] = Xl[folds[k]] @ gam
        gu += (len(folds[k]) / n) * (Xu @ gam)
    est = (gl.sum() + gu.sum()) / (n + N) + np.mean(y - gl)
    # paired deviations from the oracle versions (known g, known lambda*): variance of the cost alone
    lam_star = 0.6 * N / (n + N)
    ppi_or = np.mean(y - lam_star * fl) + lam_star * fu.mean()
    eps = y - g(fl)
    est_or = (g(fl).sum() + g(fu).sum()) / (n + N) + eps.mean()
    # in-sample (not cross-fitted) pooled AIPW: one LS fit on all labeled rows, same fit on all rows
    gam = np.linalg.lstsq(Xl, y, rcond=None)[0]
    est_in = y.mean() + (N / (n + N)) * ((Xu @ gam).mean() - (Xl @ gam).mean())
    return ppi, est, ppi - ppi_or, est - est_or, est_in - est_or


print("n,N,q,K,rel_ppi_sim,rel_ppi_formula,rel_sieve_sim,rel_sieve_formula,se_rel,cost_ppi_paired,cost_ppi_formula,cost_sieve_paired,cost_sieve_formula,cost_insample_paired,cost_insample_formula")
for (n, N, q, K) in [(100, 100, 2, 5), (100, 400, 2, 5), (100, 400, 4, 5), (100, 400, 4, 10), (50, 400, 3, 5), (200, 200, 4, 5), (200, 1000, 4, 5)]:
    r = N / n
    phi = (K - 1) / K
    kap = r * (1 + r / phi) / (1 + r) ** 2
    out = np.array([one(n, N, q, K) for _ in range(reps)])
    v = out.var(axis=0, ddof=1) * n / sigma2
    cp = (out[:, 2] ** 2).mean() * n / sigma2
    cs = (out[:, 3] ** 2).mean() * n / sigma2
    ci = (out[:, 4] ** 2).mean() * n / sigma2
    se = v / np.sqrt(reps / 2)
    f1 = 1 + rho + B / (1 + r) + (1 + rho) * r / ((1 + r) * n)
    # the sieve with q>=2 contains g exactly; for q=... g is quadratic so q>=2 is exact
    f2 = 1 + (rho + B) / (1 + r) + q * kap / n
    print(f"{n},{N},{q},{K},{v[0]:.4f},{f1:.4f},{v[1]:.4f},{f2:.4f},{se[1]:.4f},{cp:.4f},{(1+rho)*r/((1+r)*n):.4f},{cs:.4f},{q*kap/n:.4f},{ci:.4f},{q*r/((1+r)*n):.4f}")
