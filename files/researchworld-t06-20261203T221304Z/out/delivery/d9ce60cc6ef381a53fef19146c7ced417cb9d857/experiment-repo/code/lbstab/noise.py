"""Natural-noise yardsticks (P0): random removal / random flips of k comparisons, exact refit."""
import numpy as np
from . import bt


def random_change(V, beta_hat, a, family, k, R, seed):
    """Gap a^T beta after R random changes of k comparisons. family: 'remove', 'flip_swap', 'flip_pooled'.
    flip_swap: k random decided votes get A<->B swapped; flip_pooled: k random votes get a random different outcome."""
    rng = np.random.default_rng(seed)
    gaps = np.empty(R)
    decided = np.where(V.y != 0.5)[0]
    for r in range(R):
        y, w = V.y.copy(), np.ones(V.N)
        if family == "remove":
            w[rng.choice(V.N, k, replace=False)] = 0.0
        elif family == "flip_swap":
            idx = rng.choice(decided, min(k, len(decided)), replace=False)
            y[idx] = 1.0 - y[idx]
        elif family == "flip_pooled":
            idx = rng.choice(V.N, k, replace=False)
            others = np.array([[t for t in (0.0, 0.5, 1.0) if t != v] for v in y[idx]])
            y[idx] = others[np.arange(len(idx)), rng.integers(0, 2, len(idx))]
        else:
            raise ValueError(family)
        gaps[r] = a @ bt.fit(V, y=y, w=w, beta0=beta_hat)
    return gaps
