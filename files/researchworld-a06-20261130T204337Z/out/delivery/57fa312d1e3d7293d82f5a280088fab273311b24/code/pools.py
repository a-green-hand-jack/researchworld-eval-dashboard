"""Configuration pools (sub-grids of the full grid): the unit for claims about sigma_theta and K.

Regimes: random (K uniformly random configs), mixed (half from the best third, half from the worst third),
strong (random K from the best half), top (the K best: near-ties, smallest spread), all (K = full grid)."""
import numpy as np
from replay import noise_scale


def pool_sigma_theta(Y, idx):
    """Spread of the true accuracies theta_k in the pool: SD of pool accuracies minus the idiosyncratic noise."""
    Ysub = Y[:, idx]
    if len(idx) < 2:
        return 0.0
    s = noise_scale(Ysub)
    return float(np.sqrt(max(Ysub.mean(0).var(ddof=1) - s * s, 0.0)))


def make_pools(Y, K, seed=0, n_random=6, n_mixed=6, n_strong=4):
    """List of (regime, pool_index, idx) for pool size K."""
    Kfull = Y.shape[1]
    acc = Y.mean(0)
    order = np.argsort(-acc)
    rng = np.random.default_rng([seed, K])
    if K >= Kfull:
        return [("all", 0, np.arange(Kfull))]
    out = []
    for i in range(n_random):
        out.append(("random", i, np.sort(rng.choice(Kfull, K, replace=False))))
    third = Kfull // 3
    hi, lo = order[:third], order[-third:]
    if K >= 2 and K - K // 2 <= third:      # mixed needs K/2 distinct configurations in each third (not defined when K is larger)
        for i in range(n_mixed):
            kh = K // 2
            out.append(("mixed", i, np.sort(np.concatenate([rng.choice(hi, kh, replace=False),
                                                           rng.choice(lo, K - kh, replace=False)]))))
    half = order[:Kfull // 2]
    if K < len(half):      # K == len(half) would repeat the 'top' pool (the same configurations) n_strong times
        for i in range(n_strong):
            out.append(("strong", i, np.sort(rng.choice(half, K, replace=False))))
    out.append(("top", 0, np.sort(order[:K])))
    return out
