"""Plausibility scale: observed gains of fine-tunes over their declared base model (OLL), per leaf task.
Gains are observational (survivor-selected, not causal): they set a scale, not a feasibility bound."""
import numpy as np
import pandas as pd

FT_TYPES = ("🔶 fine-tuned on domain-specific datasets", "💬 chat models (RLHF, DPO, IFT, ...)")


def gain_pairs(board, types=FT_TYPES, drop_flagged=True):
    """(model index, base index) pairs with the base in the snapshot."""
    m = board.meta
    idx = {n: i for i, n in enumerate(board.models)}
    out = []
    for i, n in enumerate(board.models):
        bm = m.iloc[i]["Base Model"]
        if isinstance(bm, str) and bm in idx and bm != n and m.iloc[i]["Type"] in types:
            if drop_flagged and bool(m.iloc[i]["Flagged"]):
                continue
            out.append((i, idx[bm]))
    return np.array(out, int)


def gains(board, pairs):
    return board.S[pairs[:, 0]] - board.S[pairs[:, 1]]      # P x n


def gain_quantile(G, q=0.95):
    return np.maximum(np.quantile(G, q, axis=0), 0.0)


def coupling(G):
    """Spillover regression coefficients B[k,j] = cov(g_k, g_j)/var(g_j): raising task j by 1 lifts k by B[k,j]."""
    C = np.cov(G.T)
    B = C / np.diag(C)[None, :]
    np.fill_diagonal(B, 1.0)
    return np.clip(B, 0.0, 1.0), np.corrcoef(G.T)
