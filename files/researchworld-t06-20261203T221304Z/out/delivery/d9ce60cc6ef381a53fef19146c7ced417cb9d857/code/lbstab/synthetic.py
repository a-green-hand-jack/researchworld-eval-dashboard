"""Synthetic leaderboards with known truth (labelled SYNTHETIC wherever used; never evidence about real leaderboards).
theta_p ~ N(0, sigma^2); match-up probability of (p,q) proportional to pop_p * pop_q, pop_p = exp(alpha * g_p), g_p ~ N(0,1)
(alpha = 0: uniform pairing); outcome by Davidson (ties more likely between close players): with pi=exp(theta),
P(i wins)=pi_i/D, P(tie)=nu sqrt(pi_i pi_j)/D, P(j wins)=pi_j/D, D = pi_i+pi_j+nu sqrt(pi_i pi_j); position A (c=+1) is i with a
position advantage gamma added to theta_i. Ties enter the fit as half-wins, exactly as in the real-data pipeline."""
import numpy as np
from .bt import Votes


def make(P, N, sigma=0.5, alpha=0.0, nu=0.0, gamma=0.1, seed=0, theta=None):
    rng = np.random.default_rng(seed)
    th = rng.normal(0, sigma, P) if theta is None else theta
    pop = np.exp(alpha * rng.normal(size=P))
    pp = np.outer(pop, pop); np.fill_diagonal(pp, 0); pp = pp[np.triu_indices(P, 1)]
    pp /= pp.sum()
    iu, ju = np.triu_indices(P, 1)
    pick = rng.choice(len(pp), N, p=pp)
    i, j = iu[pick], ju[pick]
    flip = rng.random(N) < 0.5
    i, j = np.where(flip, j, i), np.where(flip, i, j)
    ti = th[i] + gamma
    pi, pj = np.exp(ti), np.exp(th[j])
    D = pi + pj + nu * np.sqrt(pi * pj)
    u = rng.random(N)
    y = np.where(u < pi / D, 1.0, np.where(u < (pi + nu * np.sqrt(pi * pj)) / D, 0.5, 0.0))
    V = Votes(i, j, y, np.ones(N), P, [f"s{p}" for p in range(P)], None)
    V.theta = th
    return V
