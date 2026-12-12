"""Closed forms (score-space cost, no binding ceilings) for the two rules whose exact optimum is explicit,
and the mean-vs-median comparison built from them.

(Weighted) mean, weights w (sum 1), threshold m*, G = m* - w.s:
    min_delta ||delta/sigma||_gamma^gamma  s.t.  w.delta >= G   =>   I = G^gamma / (sum_j (w_j sigma_j)^g')^(gamma-1),  g' = gamma/(gamma-1)
    (Holder: I^(1/gamma) = G / ||w sigma||_{g'}); gamma=1: I = G / max_j w_j sigma_j; gamma->inf: I^(1/gamma) -> G / sum_j w_j sigma_j.
k-th-largest (median for k=ceil((n+1)/2)): lift the k cheapest tasks to the threshold m_q:
    I = sum of the k smallest ((m_q - s_j)^+/sigma_j)^gamma .
"""
import numpy as np


def closed_mean(s, sigma, w, m_star, gamma):
    G = m_star - float(w @ s)
    if G <= 0:
        return 0.0
    ws = w * sigma
    if gamma == 1:
        return G / ws.max()
    if np.isinf(gamma):
        return (G / ws.sum()) ** 1  # cost^(1/gamma) limit; caller handles the exponent
    gp = gamma / (gamma - 1.0)
    return G ** gamma / (np.sum(ws ** gp)) ** (gamma - 1.0)


def closed_mean_root(s, sigma, w, m_star, gamma):
    """I^(1/gamma): comparable across gamma and finite at gamma=inf."""
    G = m_star - float(w @ s)
    if G <= 0:
        return 0.0
    ws = w * sigma
    if np.isinf(gamma):
        return G / ws.sum()
    if gamma == 1:
        return G / ws.max()
    gp = gamma / (gamma - 1.0)
    return G / np.sum(ws ** gp) ** (1.0 / gp)


def closed_quantile_root(s, sigma, m_q, k, gamma):
    z = np.maximum(m_q - s, 0.0) / sigma
    zs = np.sort(z)[:k]
    if np.isinf(gamma):
        return zs.max()
    if gamma == 1:
        return zs.sum()
    return np.sum(zs ** gamma) ** (1.0 / gamma)


def flip_profile(s, sigma, w, m_mean, m_q, k, gammas):
    """log ratio log(I_mean / I_median) on a gamma grid (negative: mean cheaper to game), and flip locations."""
    lr = []
    for g in gammas:
        a = closed_mean_root(s, sigma, w, m_mean, g)
        b = closed_quantile_root(s, sigma, m_q, k, g)
        lr.append(np.log(max(a, 1e-300)) - np.log(max(b, 1e-300)))
    lr = np.array(lr)
    # root (in 1/gamma-scale the ratio is I^(1/g) ratio; log I ratio = g * log root-ratio) -> same sign
    sign = np.sign(lr)
    flips = [(gammas[i], gammas[i + 1]) for i in range(len(gammas) - 1) if sign[i] * sign[i + 1] < 0]
    return lr, flips
