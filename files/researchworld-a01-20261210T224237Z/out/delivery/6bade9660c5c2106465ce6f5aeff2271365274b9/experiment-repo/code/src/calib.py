"""Lineage calibration for the Open LLM board: gains of a model over its own `Base Model` when that base is also on the board (descriptive, conditional, survivorship-prone)."""
import numpy as np

def lineage_pairs(B):
    df = B.meta; idx = {n: i for i, n in enumerate(df.fullname)}
    ch, ba = [], []
    for i, (fn, b) in enumerate(zip(df.fullname, df['Base Model'])):
        if b in idx and b != fn: ch.append(i); ba.append(idx[b])
    return np.array(ch), np.array(ba)

def gains(B):
    ch, ba = lineage_pairs(B); return B.S[ch] - B.S[ba], ch, ba

def positive_quantile(G, q):
    return np.array([np.percentile(G[:, t][G[:, t] > 0], q) for t in range(G.shape[1])])

def g_bootstrap(G, q=50, B=1000, seed=0):
    rng = np.random.default_rng(seed); n = len(G)
    return np.array([positive_quantile(G[rng.integers(0, n, n)], q) for _ in range(B)])
