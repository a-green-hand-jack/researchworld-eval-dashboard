"""Explainer wrappers (shap library) + exact references. Value function: interventional / marginal expectation
v(S) = mean_b f(x_S, b_{-S}) over a background set b; players = raw attributes; f = P(y=1 | x)."""
import os, sys, itertools, warnings
import numpy as np, joblib
import shap
from math import comb, factorial
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

warnings.filterwarnings("ignore")


def load_art(ds, kind, seed=0):
    d = os.path.join(RES, "artifacts", ds)
    z = np.load(os.path.join(d, "data.npz"), allow_pickle=True)
    model = joblib.load(os.path.join(d, f"model_{kind}_s{seed}.joblib"))
    return z, model


def budget_M(c, d):
    """coalition-evaluation budget: c blocks of (2d+1) coalitions (= c antithetic permutations for Permutation SHAP)"""
    return int(c * (2 * d + 1))


def seed_for(*key):
    return int(np.random.SeedSequence([int(k) for k in key]).generate_state(1)[0] % (2**31 - 1))


def run_kernel(f, bg, x, M, seed, l1=False):
    """One run of shap.KernelExplainer for one instance. M='auto' -> shap default (2d+2048, l1=num_features(10))."""
    np.random.seed(seed)
    ex = shap.KernelExplainer(f, bg)
    if M == "auto":
        phi = ex.shap_values(x[None], silent=True)
    else:
        phi = ex.shap_values(x[None], nsamples=int(M), l1_reg=("num_features(10)" if l1 else False), silent=True)
    return np.asarray(phi).reshape(-1), float(ex.expected_value)


def run_perm(f, bg, x, M, seed):
    """One run of shap.PermutationExplainer with max_evals=M (npermutations = M // (2d+1))."""
    np.random.seed(seed)
    masker = shap.maskers.Independent(bg, max_samples=len(bg))
    ex = shap.PermutationExplainer(f, masker, seed=seed)
    e = ex(x[None], max_evals=int(M), silent=True)
    return np.asarray(e.values).reshape(-1), float(np.asarray(e.base_values).reshape(-1)[0])


def exact_enum(f, bg, x, chunk=2**14):
    """Exact interventional Shapley values by full enumeration of 2^d coalitions (d <= ~14)."""
    d = len(x)
    masks = ((np.arange(2**d)[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)
    v = np.empty(2**d)
    for s in range(0, 2**d, chunk):
        m = masks[s:s + chunk]
        Z = np.where(m[:, None, :], x[None, None, :], bg[None, :, :])  # (chunk, B, d)
        v[s:s + chunk] = f(Z.reshape(-1, d)).reshape(len(m), -1).mean(1)
    size = masks.sum(1)
    w = np.array([factorial(k) * factorial(d - k - 1) / factorial(d) for k in range(d)])
    phi = np.zeros(d)
    idx = np.arange(2**d)
    for j in range(d):
        without = idx[~masks[:, j]]
        phi[j] = np.sum(w[size[without]] * (v[without | (1 << j)] - v[without]))
    return phi, v[0], v[-1]


def exact_tree(model, bg, x, kind):
    """Exact interventional TreeSHAP in probability space for tree models (rf/xgb)."""
    if kind == "xgb":
        ex = shap.TreeExplainer(model, data=bg, feature_perturbation="interventional", model_output="probability")
        return np.asarray(ex.shap_values(x[None], check_additivity=False)).reshape(-1)
    ex = shap.TreeExplainer(model, data=bg, feature_perturbation="interventional")
    sv = np.asarray(ex.shap_values(x[None], check_additivity=False))
    return sv.reshape(-1) if sv.ndim == 1 or sv.shape[-1] != 2 else sv[..., 1].reshape(-1)


# ------------------------------------------------------------------ Leverage SHAP (Musco & Witter, 2025), background-averaged game
def run_lev(f, bg, x, M, seed, chunk=400):
    """One run of Leverage SHAP (paired sampling, leverage-score sampling w/o replacement, projected regression),
    following leverageshap/estimators/leverage_shap.py (MIT; commit in third_party/COMMIT.txt) with our value function
    v(S) = mean_b f(x_S, b_-S).  M = number of sampled coalitions (num_samples)."""
    from scipy.special import comb as binom
    from third_party.lev_sampling import CoalitionSampler
    n = len(x)
    M = max(int(M), 6)
    sampler = CoalitionSampler(n_players=n, sampling_weights=np.ones(n - 1), pairing_trick=True, random_state=seed)
    sampler.sample(M)
    Z = sampler._sampled_coalitions_matrix.astype(float)
    sizes = Z.sum(1)
    probs = sampler._sampled_coalitions_probability
    keep = np.where((sizes > 0) & (sizes < n))[0]
    Z, sizes, probs = Z[keep], sizes[keep], probs[keep]
    vals = np.empty(len(Z))
    for s in range(0, len(Z), chunk):
        m = Z[s:s + chunk].astype(bool)
        X = np.where(m[:, None, :], x[None, None, :], bg[None, :, :])
        vals[s:s + chunk] = f(X.reshape(-1, n)).reshape(len(m), -1).mean(1)
    v0 = float(np.mean(f(bg))); v1 = float(f(x[None])[0])
    adj = (vals - v0) - (v1 - v0) * sizes / n
    w = 1 / (binom(n, sizes) * sizes * (n - sizes))
    kw = w / probs
    P = np.eye(n) - np.ones((n, n)) / n
    WT = Z.T * kw
    Atb = P @ WT @ adj
    AtA = P @ WT @ Z @ P
    sol = np.linalg.lstsq(AtA, Atb, rcond=None)[0]
    return sol + (v1 - v0) / n, v0
