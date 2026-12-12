import numpy as np
OLL_STRATA = [(1, 1, 1), (2, 10, 9), (11, 50, 100), (51, 200, 150), (201, 1000, 150), (1001, 2500, 100), (2501, 5000, 91)]  # (rank lo, rank hi, sample size)

def oll_targets(n, seed=0):
    """Fixed, rule-independent target set for rank-based rules on Open LLM: stratified by rank under the board's own rule (index = rank-1)."""
    rng = np.random.default_rng(seed); out = []
    for lo, hi, k in OLL_STRATA:
        pool = np.arange(lo - 1, min(hi, n)); out.append(np.sort(rng.choice(pool, size=min(k, len(pool)), replace=False)))
    return np.concatenate(out)
