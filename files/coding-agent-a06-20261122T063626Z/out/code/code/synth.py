"""Synthetic populations: configs share question difficulty (loading a) and family noise (rho); true skill spread tau (probit units)."""
import numpy as np
from scipy.stats import norm

def gen_pop(K, N, pbar=0.35, tau=0.1, a=1.0, rho=0.0, nfam=8, omega=1.0, seed=0):
    rng = np.random.default_rng(seed)
    g = rng.standard_normal(N); s = tau * rng.standard_normal(K)
    fam = rng.integers(nfam, size=K); F = rng.standard_normal((nfam, N)); E = rng.standard_normal((K, N))
    noise = omega * (np.sqrt(rho) * F[fam] + np.sqrt(1 - rho) * E)
    sd = np.sqrt(a * a + omega * omega + tau * tau)
    mu = norm.ppf(pbar) * sd
    eta = mu + s[:, None] - a * g[None, :] + noise
    return (eta > 0).astype(np.float32)

def sigma_eps2(X):
    """max_c Var of eps_c = x_c - mean_c' x_c' (population variance over questions)."""
    E = X - X.mean(0, keepdims=True)
    return float(E.var(1).max()), float(E.var(1).mean())

def bernstein_bound(sig2, B, n):
    if B <= 1: return 0.0
    return float(np.sqrt(2 * sig2 * np.log(B) / n) + 2 * np.log(B) / (3 * n))

def gaussian_plugin_gap(X, B, n, rng, draws=400, M=4000, subsets=1):
    """Predicted E[G] for RS(B): eps_bar ~ N(0, Sigma_eps/n) from the population covariance (via M sampled questions), theta = population accuracy.
    Uses the finite-population correction (1 - n/N)."""
    Kg, N = X.shape; th = X.mean(1)
    cols = rng.choice(N, size=min(M, N), replace=False); out = []
    for _ in range(draws):
        cand = rng.choice(Kg, size=B, replace=False)
        Xc = X[cand][:, cols]; E = Xc - Xc.mean(0, keepdims=True); E = E - E.mean(1, keepdims=True)
        z = rng.standard_normal(E.shape[1])
        eb = E @ z / np.sqrt(E.shape[1]) * np.sqrt((1 - n / N) / n)
        j = np.argmax(th[cand] + eb); out.append(eb[j])
    return float(np.mean(out))
