"""Synthetic response-matrix generator with controlled K, n, spread, correlation (low-rank structure) and accuracy.
logit P[c,i] = a + tau*g_c + b_i + sum_f lam_cf z_fi*su_f + e_ci*se ; outcome ~ Bernoulli.  Truth = mean over a large held-out item block."""
import numpy as np

def make_pool(rng, Kp=64, N_search=3000, N_truth=20000, base=0.30, tau=0.25, sb=1.0, su=0.6, rank=0, se=0.0, features=False):
    N = N_search + N_truth
    a = np.log(base / (1 - base))
    g = rng.standard_normal(Kp) * tau                   # config quality (logit)
    b = rng.standard_normal(N) * sb                      # item difficulty shared by all configs
    L = np.zeros((Kp, N)); lam = np.zeros((Kp, 0))
    if rank > 0:
        lam = rng.standard_normal((Kp, rank)); z = rng.standard_normal((rank, N)) * su
        L = lam @ z / np.sqrt(rank)
    L = L + rng.standard_normal((Kp, N)) * se
    P = 1 / (1 + np.exp(-(a + g[:, None] + b[None, :] + L)))
    R = (rng.random((Kp, N)) < P).astype(np.int8)
    if features:   # config features for the adaptive proposal (drawn after the data, so pools are unchanged): loadings + noisy standardised quality
        r2 = np.random.default_rng(int(np.abs(g).sum() * 1e6) % (2 ** 31) + Kp)
        zq = g / tau if tau > 0 else np.zeros(Kp)
        F = np.concatenate([lam, (zq + 0.5 * r2.standard_normal(Kp))[:, None], np.ones((Kp, 1))], 1)
        return R[:, :N_search], R[:, N_search:], F / np.linalg.norm(F, axis=1, keepdims=True)
    return R[:, :N_search], R[:, N_search:]              # U (search universe), T (truth items)
