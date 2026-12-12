"""Explainers run as published, each given a budget of coalition evaluations M.

Every explainer sees the model through `f(rows)`, one output per row, and calls it on the rows it builds.
With a value table (d <= 12) that `f` is a row lookup, so the explainer's own code and randomness run
unchanged and the cost is the rows it requested. Each run is seeded; the returned `rows` counts model
evaluations (rows) and `std` is the explainer's own standard error where it reports one.
"""
import warnings
import numpy as np
import shap
from shapreg import removal, games, shapley, shapley_unbiased
from leverageshap.estimators.leverage_shap import LeverageSHAP

warnings.filterwarnings("ignore")


class BackgroundGame:
    """Interventional value game of the Musco & Witter estimator: v(S) = mean_j f(x_S, b_j) over the background.

    Their released code uses one baseline; here the baseline is replaced by the background mean, the same
    value function every other arm targets.
    """

    def __init__(self, f, x, bg):
        self.f, self.x, self.bg = f, x, bg
        self.n = len(x)

    def value(self, S):
        S = np.asarray(S, dtype=bool)
        rows = np.where(S[:, None, :], self.x[None, None, :], self.bg[None, :, :])
        return self.f(rows.reshape(-1, self.n)).reshape(S.shape[0], -1).mean(axis=1)

    def edge_cases(self):
        v0 = float(self.f(self.bg).mean())
        v1 = float(self.f(self.x[None, :])[0])
        return v0, v1


def kernel_shap(f, x, bg, nsamples, seed, l1_reg=0):
    np.random.seed(seed)
    explainer = shap.KernelExplainer(f, bg)
    phi = explainer.shap_values(x, nsamples=nsamples, l1_reg=l1_reg, silent=True)
    return np.asarray(phi, dtype=float), None


def kernel_shap_default(f, x, bg, seed):
    """shap's default arguments (nsamples='auto', l1_reg='num_features(10)')."""
    np.random.seed(seed)
    phi = shap.KernelExplainer(f, bg).shap_values(x, silent=True)
    return np.asarray(phi, dtype=float), None


def permutation_shap(f, x, bg, max_evals, seed):
    explainer = shap.PermutationExplainer(f, bg, seed=seed)
    return np.asarray(explainer(x[None], max_evals=max_evals, silent=True).values[0], dtype=float), None


def sampling_shap(f, x, bg, nsamples, seed):
    np.random.seed(seed)
    phi = shap.SamplingExplainer(f, bg).shap_values(x, nsamples=nsamples, silent=True)
    return np.asarray(phi, dtype=float), None


def covert_lee(f, x, bg, coalitions, seed, unbiased=False):
    """Covert & Lee (2021) regression estimators with their own standard errors (shapley-regression).

    `coalitions` is the number of coalitions evaluated: with paired sampling each draw is evaluated with its
    complement, so the batch is coalitions // 2.
    """
    np.random.seed(seed)
    imputer = removal.MarginalExtension(bg, f)
    game = games.PredictionGame(imputer, x)
    fn = shapley_unbiased.ShapleyRegression if unbiased else shapley.ShapleyRegression
    batch = max(coalitions // 2, 2)
    res = fn(game, batch_size=batch, n_samples=batch, detect_convergence=False, bar=False)
    return np.asarray(res.values, dtype=float), np.asarray(res.std, dtype=float)


def leverage_shap(f, x, bg, coalitions, seed):
    """Leverage SHAP (Musco & Witter 2024, ICLR 2025), authors' released sampler and projected regression."""
    game = BackgroundGame(f, x, bg)
    est = LeverageSHAP(len(x), game, paired_sampling=True, random_state=seed)
    return np.asarray(est.shap_values(coalitions), dtype=float), None


def covert_lee_converged(f, x, bg, seed, thresh, max_coalitions=200_000):
    """Paired Covert & Lee regression run until its own convergence test passes (reference targets, d > 10).

    `thresh` is shapreg's convergence threshold; `max_coalitions` caps the run and is reported when hit.
    """
    np.random.seed(seed)
    imputer = removal.MarginalExtension(bg, f)
    game = games.PredictionGame(imputer, x)
    res = shapley.ShapleyRegression(game, batch_size=512, detect_convergence=True, thresh=thresh,
                                    n_samples=max_coalitions, bar=False)
    return np.asarray(res.values, dtype=float), np.asarray(res.std, dtype=float)
