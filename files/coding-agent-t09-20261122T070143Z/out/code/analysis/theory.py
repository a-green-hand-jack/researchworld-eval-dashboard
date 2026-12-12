"""Closed-form / semi-analytic predictions that are compared with simulation in the paper.
 (a) predicted_sd: sres*sqrt(Lambda/n) is computed per repetition in sim.py (conditional leverage law).
 (b) lambda_bern: Lambda for the [z, f] / [z, c/dbar] OLS under Bernoulli(p): (1 + d_H)/(p(1-p)) / (1 + dbar)/(p(1-p)).
 (c) dense_limit_bias(g, p): g'(p) - (g(1)-g(0)), the bias of linear-in-f OLS when exposure is concentrated at p.
 (d) degree_confounding_bias: omitted-variable bias of exposure-feature OLS when the baseline a_i correlates with degree."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code"))
import numpy as np
from scipy.stats import binom
import sim

def g_fun(mech):
    return lambda f: sim._g(mech, np.asarray(f, dtype=float))

def dense_limit_bias(mech, p, h=1e-5):
    g = g_fun(mech)
    return float((g(p + h) - g(p - h)) / (2 * h) - (g(1.0) - g(0.0)))

def lambda_bern(net, p, kind="f"):
    if kind == "f":
        return (1 + 1 / np.mean(1 / net.deg)) / (p * (1 - p))
    return (1 + net.deg.mean()) / (p * (1 - p))

def exposure_moments(net, p, mech):
    """E[s_i], Var[s_i] of the exposure feature s_i = g(f_i) (or c_i/dbar for 'count') under Bernoulli(p)."""
    deg = net.deg.astype(int)
    m = np.zeros(net.n); v = np.zeros(net.n)
    if mech == "count":
        m = p * deg / net.dbar; v = deg * p * (1 - p) / net.dbar ** 2
        return m, v
    g = g_fun(mech if mech not in ("twohop", "interact", "hetero") else "linear")
    for d in np.unique(deg):
        k = np.arange(d + 1); w = binom.pmf(k, d, p); s = g(k / d)
        mu = (w * s).sum(); var = (w * (s - mu) ** 2).sum()
        idx = deg == d
        m[idx] = mu; v[idx] = var
    return m, v

def degree_confounding_bias(pop, p, mech=None):
    """Omitted-variable bias of the GATE from OLS on [1, z, s_i] (s = true exposure feature, no degree control)
    in population `pop` under Bernoulli(p): slope bias = Cov_i(E s_i, a_i) / (Var_i(E s_i) + mean_i Var(s_i)),
    times the feature's counterfactual contrast (1 for the normalised features used here)."""
    mech = mech or pop.mech
    m, v = exposure_moments(pop.net, p, mech)
    a = pop.a
    cov = np.mean((m - m.mean()) * (a - a.mean()))
    tot = np.var(m) + v.mean()
    return float(cov / tot)
