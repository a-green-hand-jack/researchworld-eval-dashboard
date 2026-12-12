"""Unit-level decomposition of the error of a regression estimator by degree (H5, hub concentration).
tau_hat = c' beta_hat = sum_i w_i y_i with influence weights w_i = c' (X'X)^-1 x_i  (standardised features), and
tau_hat = mean_i Dhat_i with Dhat_i = (x_i(1) - x_i(0))' beta_hat the fitted counterfactual contrast of unit i. With
e_i = Dhat_i - (mu_i(1) - mu_i(0)):
  bias contribution of a set B       = (1/n) sum_{i in B} mean_r e_i          (sums over all units to the bias of tau_hat)
  squared-bias share of B            = sum_{B} ebar_i^2 / sum_all ebar_i^2
  noise-variance share of B          = sum_{B} mean_r w_i^2 / sum_all mean_r w_i^2   (iid-noise part of Var(tau_hat))."""
import numpy as np
from . import estimators as est
from .mechanisms import draw_noise


def decompose(ctx, mech, design, feat_name, sigma, R, rng_a, rng_n):
    n = ctx.n
    Z = design.draw(R, rng_a)
    eps = draw_noise(ctx, R, sigma, 0.0, rng_n)
    Y = mech.mu(Z) + eps
    E = ctx.exposures(Z)
    X = est.feature_matrix(feat_name, E, ctx, mech)
    X1 = est.feature_matrix(feat_name, ctx.exposures(np.ones(n)), ctx, mech)[:, :, 0]
    X0 = est.feature_matrix(feat_name, ctx.exposures(np.zeros(n)), ctx, mech)[:, :, 0]
    b_s, Xs, resid, G, mu, sd = est.ols_fit(X, Y)
    dx = X1 - X0                                         # (n,k)
    mc = ((X1.mean(0) - X0.mean(0))[:, None] / sd)       # (k,R) standardised contrast of means (mu cancels)
    w = np.einsum("kr,rkl,nlr->nr", mc, G, Xs)           # (n,R) influence weights
    Dhat = np.einsum("nk,kr,rk->nr", dx, 1.0 / sd, b_s)  # (n,R)
    m1 = mech.mu(np.ones(n))[:, 0]
    m0 = mech.mu(np.zeros(n))[:, 0]
    e = Dhat - (m1 - m0)[:, None]
    return dict(ebar=e.mean(1), w2=(w ** 2).mean(1), tau_hat_check=Dhat.mean(0))
