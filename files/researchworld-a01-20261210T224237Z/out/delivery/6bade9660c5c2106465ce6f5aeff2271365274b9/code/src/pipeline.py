"""Cost-to-first for score-based and rank-based rules over a board, in calibration-free units."""
import numpy as np
from scorerules import *

def unit_weights(B, unit, targets):
    T = len(targets); S = B.S[targets]; head = B.U[None] - S
    if unit == 'raw': return np.ones((T, B.m))
    if unit == 'sd':  return np.broadcast_to(1.0 / B.sigma, (T, B.m)).copy()
    if unit == 'hr':  return 1.0 / np.maximum(head, 1e-12)
    if unit in ('fte', 'fte75', 'fte90'):                 # Open LLM only: 1 FTE = median / p75 / p90 of the positive lineage gains on the task
        from calib import gains, positive_quantile
        G = gains(B)[0]; g = positive_quantile(G, {'fte': 50, 'fte75': 75, 'fte90': 90}[unit])
        return np.broadcast_to(1.0 / g, (T, B.m)).copy()
    raise ValueError(unit)

def rule_scores(B, rule):
    S = B.S
    if rule == 'mean': return S.mean(1)
    if rule == 'meanz': return ((S - S.mean(0)) / B.sigma).mean(1)
    if rule == 'min': return S.min(1)
    if rule == 'max': return S.max(1)
    if rule.startswith('pm'): return power_mean(S, float(rule[2:]))           # pm-1, pm-2, pm-4, pm-8, pm0.5, pm0 (geometric)
    if rule.startswith('trim'): return trimmed_mean(S, int(rule[4:]))         # trimK: drop K lowest and K highest
    raise ValueError(rule)

def solve_score_rule(B, rule, targets, unit, cap=None, tau_override=None):
    S = B.S; s0 = S[targets]; W = unit_weights(B, unit, targets); cap = B.U[None] - s0 if cap is None else np.minimum(cap, B.U[None] - s0)
    f = rule_scores(B, rule); tau = top_other(f)[targets] if tau_override is None else tau_override[targets]
    ft = f[targets]
    if rule == 'mean':   c, d = solve_linear(s0, np.ones(B.m), B.m * (tau - ft), W, cap)
    elif rule == 'meanz': 
        a = 1.0 / B.sigma; c, d = solve_linear(s0, a, B.m * (tau - ft), W, cap)   # rule value = mean z, gain per point a_t/m
    elif rule == 'min':  c, d = solve_min(s0, tau, W, cap)
    elif rule == 'max':                                   # one task at the rivals' best value suffices: cheapest single task
        d1 = np.maximum(tau[:, None] - s0, 0.0); cc = np.where(d1 <= cap + 1e-12, W * d1, np.inf); j = cc.argmin(1)
        c = cc[np.arange(len(j)), j]; d = np.zeros_like(s0); d[np.arange(len(j)), j] = d1[np.arange(len(j)), j]
    elif rule.startswith('pm'):
        rho = float(rule[2:])
        c, d = solve_convex_pm(s0, tau, rho, W, cap) if rho > 1 else solve_concave_pm(s0, B.U, tau, rho, W, cap)
    elif rule.startswith('trim'):
        k = int(rule[4:]); j = B.m - 2 * k
        if j == 1: c, d = solve_median_odd(s0, tau, W, cap)
        else: c, d = solve_trimmed_milp(s0, tau, k, W, cap)
    else: raise ValueError(rule)
    first = ft >= tau - 1e-12
    c = np.where(first, 0.0, c); d = np.where(first[:, None], 0.0, d)
    return c, d
