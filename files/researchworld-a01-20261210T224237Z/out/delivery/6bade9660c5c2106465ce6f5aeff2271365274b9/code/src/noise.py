"""Credible-first margin: the target must beat the binding rival's rule value by k standard errors of the difference.
SE of a rule value by the delta method with independent binomial item noise per task, v_t = a_t (1 - a_t) / n_q_t (a_t = accuracy fraction of the model on task t, in board points x slope^2);
the difference of two models is the root of the summed variances (conservative: ignores the positive correlation of two models scored on the same items)."""
import numpy as np
from scorerules import power_mean, trimmed_mean

def rule_fn(rule):
    if rule == 'mean': return lambda X: X.mean(-1)
    if rule == 'min': return lambda X: X.min(-1)
    if rule == 'meanz': raise ValueError('use the mean gradient scaled by 1/sigma outside')
    if rule.startswith('pm'): return lambda X, r=float(rule[2:]): power_mean(X, r)
    if rule.startswith('trim'): return lambda X, k=int(rule[4:]): trimmed_mean(X, k)
    raise ValueError(rule)

def se_rule(rule, X, var, scale=None):
    """X: (k, m) scores on the board scale, var: (k, m) variances on the same scale.  scale: (m,) multiplies the score on task t before aggregation (z-scoring)."""
    if rule == 'meanz': g = np.broadcast_to(1.0 / (scale * X.shape[1]), X.shape); return np.sqrt((g ** 2 * var).sum(1))
    f = rule_fn(rule); h = 1e-5 * np.maximum(np.abs(X).max(1, keepdims=True), 1e-9); G = np.empty_like(X)
    for t in range(X.shape[1]):
        Xp = X.copy(); Xm = X.copy(); Xp[:, t] += h[:, 0]; Xm[:, t] = np.maximum(Xm[:, t] - h[:, 0], 0)
        G[:, t] = (f(Xp) - f(Xm)) / (Xp[:, t] - Xm[:, t])
    return np.sqrt((G ** 2 * var).sum(1))

def noisy_tau(rule, S, var, k, scale=None):
    """tau'_p = tau_p + k * SE(f(s_p) - f(s_r*)), r* = the rival attaining tau_p; returns (tau', tau, r*)."""
    from scorerules import top_other
    f = {'meanz': lambda S: ((S - S.mean(0)) / scale).mean(1)}.get(rule, lambda S: rule_fn(rule)(S))(S); n = len(f)
    o = np.argsort(-f, kind='stable'); best, second = o[0], o[1]; rstar = np.where(np.arange(n) == best, second, best)
    tau = f[rstar]; se_p = se_rule(rule, S, var, scale); se_r = se_p[rstar]
    return tau + k * np.sqrt(se_p ** 2 + se_r ** 2), tau, rstar
