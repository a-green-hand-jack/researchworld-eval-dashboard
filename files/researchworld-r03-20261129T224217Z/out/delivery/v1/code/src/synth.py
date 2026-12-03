"""Synthetic factor-analysis matrices with known (Lambda, Psi): one-factor, block, power-law spectra."""
import numpy as np


def make_truth(kind, N, snr, rng, r_block=5, r_pow=10, a=1.0, psi_spread=1.0):
    """Returns Lambda (N x r), psi (N,) with psi = 1 and mean_j ||l_j||^2 = snr (so snr is the per-benchmark signal-to-noise)."""
    # psi_spread > 1: psi_j log-uniform over a factor psi_spread (geometric mean 1); the unequal-psi cell of H5
    psi = np.ones(N) if psi_spread == 1.0 else 10 ** (rng.uniform(-0.5, 0.5, N) * np.log10(psi_spread))
    if kind == 'one':
        L = rng.uniform(0.5, 1.5, (N, 1)) * np.sign(rng.standard_normal((N, 1)) + 3)
    elif kind == 'block':
        L = np.zeros((N, r_block))
        for j in range(N):
            L[j, j % r_block] = rng.uniform(0.5, 1.5)
    elif kind == 'power':
        s = np.arange(1, r_pow + 1) ** (-a)
        L = rng.standard_normal((N, r_pow)) * s
    else:
        raise ValueError(kind)
    L = L * np.sqrt(snr / (L ** 2).sum(1).mean())
    return L, psi


def sample(L, psi, M, rng):
    Z = rng.standard_normal((M, L.shape[1]))
    return Z @ L.T + rng.standard_normal((M, L.shape[0])) * np.sqrt(psi)
