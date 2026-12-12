"""Prediction-only estimators with explicit inputs, budget and fit validity."""

from dataclasses import dataclass

import numpy as np
import shap

from audit.game import direct, fresh_edges, mask_ids, powers
from audit.vendor.leverage import LeverageSHAP


@dataclass
class Estimate:
    phi: np.ndarray
    masks: np.ndarray
    effective_k: int
    d_active: int
    rank: int
    status: str


def finish(phi, masks, effective_k, d_active, rank, edge_diff):
    if rank < d_active - 1:
        status = 'rank_deficient'
    elif not np.isfinite(phi).all():
        status = 'nonfinite'
    elif abs(float(np.sum(phi)) - edge_diff) > 5e-9:
        status = 'endpoint_mismatch'
    else:
        status = 'ok'
    return Estimate(phi if status == 'ok' else np.full_like(phi, np.nan),
                    masks, effective_k, d_active, rank, status)


class RankCheckedKernel(shap.KernelExplainer):
    """SHAP 0.50.0 sampling and fitting, explicitly reject unidentified dense fits."""

    def solve(self, fraction_evaluated, dim):
        z = self.maskMatrix[:self.nsamplesAdded][self.kernelWeights[:self.nsamplesAdded] > 0]
        design = z[:, :-1] - z[:, -1, None]
        self.fit_rank = np.linalg.matrix_rank(design) if len(design) else 0
        if self.fit_rank < self.M - 1:
            return np.full(self.M, np.nan), np.full(self.M, np.nan)
        return super().solve(fraction_evaluated, dim)


class OfflineKernel(RankCheckedKernel):
    """Same SHAP mask sampler and solve; replace only synthetic evaluation with a lookup."""

    def __init__(self, v, bg):
        self.v = v
        super().__init__(self.endpoints, bg, link='identity')

    def endpoints(self, X):
        if len(X) == 1:
            return np.array([self.v[-1]])
        assert len(X) == len(self.data.data)
        return np.full(len(X), self.v[0])

    def allocate(self):
        # Same mask, weight and mean structures as the pinned library. Do not
        # allocate the unneeded background-by-mask predictor input/output arrays.
        self.maskMatrix = np.zeros((self.nsamples, self.M))
        self.kernelWeights = np.zeros(self.nsamples)
        self.ey = np.zeros((self.nsamples, self.D))
        self.nsamplesAdded = self.nsamplesRun = 0

    def addsample(self, x, m, w):
        self.maskMatrix[self.nsamplesAdded] = m
        self.kernelWeights[self.nsamplesAdded] = w
        self.nsamplesAdded += 1

    def run(self):
        assert self.D == 1
        masks = self.maskMatrix[:self.nsamplesAdded].astype(np.int64) @ powers(self.data.groups_size)[self.varyingInds]
        self.ey[:self.nsamplesAdded, 0] = self.v[masks]
        self.nsamplesRun = self.nsamplesAdded


def kernel(explainer, x, k, seed):
    np.random.seed(seed)
    phi = explainer.shap_values(x, nsamples=k, l1_reg=0, silent=True)
    if explainer.M > 1:
        masks = (explainer.maskMatrix[:explainer.nsamplesAdded].astype(np.int64)
                 @ powers(len(x))[explainer.varyingInds])
        rank, effective_k = explainer.fit_rank, explainer.nsamples
    else:
        masks, rank, effective_k = np.empty(0, dtype=np.int64), 0, 0
    # If a feature really does not vary, mask coordinates do not need to include it.
    return finish(phi, masks, effective_k, explainer.M, rank,
                  float(explainer.fx[0] - explainer.fnull[0]))


class LeverageGame:
    def __init__(self, eval_ids, v0, v1):
        self.eval_ids, self.v0, self.v1 = eval_ids, v0, v1

    def value(self, z):
        self.z = z
        self.masks = mask_ids(z)
        return self.eval_ids(self.masks)

    def edge_cases(self):
        return self.v0, self.v1


def leverage(eval_ids, v0, v1, d, k, seed):
    assert k >= 4 and k % 2 == 0 and k <= (1 << d) - 2
    game = LeverageGame(eval_ids, v0, v1)
    phi = LeverageSHAP(n=d, game=game, random_state=seed, paired_sampling=True).shap_values(k + 2)
    design = game.z.astype(np.float64)
    design = design[:, :-1] - design[:, -1, None]
    rank = np.linalg.matrix_rank(design) if len(design) else 0
    return finish(phi, game.masks, k, d, rank, v1 - v0)


def permutation(eval_ids, v0, v1, d, k, seed):
    """One full schedule of antithetic pairs, disjoint independent halves."""
    n = k // (2 * (d - 1))
    assert k == n * 2 * (d - 1) and n >= 2 and n % 2 == 0
    rng = np.random.default_rng(seed)
    fwd = np.stack([rng.permutation(d) for _ in range(n)])
    orders = np.stack([fwd, fwd[:, ::-1]], axis=1)
    interior = np.cumsum(powers(d)[orders], axis=-1)[..., :-1]
    vals = np.empty((n, 2, d + 1))
    vals[..., 0], vals[..., -1] = v0, v1
    masks = interior.ravel()
    vals[..., 1:-1] = eval_ids(masks).reshape(interior.shape)
    # Scatter path increments by original feature; keep duplicate masks as scored slots.
    effects = np.empty_like(orders, dtype=np.float64)
    np.put_along_axis(effects, orders, np.diff(vals, axis=-1), axis=-1)
    a = finish(effects[:n // 2].mean(axis=(0, 1)), masks[:k // 2], k // 2, d, d - 1, v1 - v0)
    b = finish(effects[n // 2:].mean(axis=(0, 1)), masks[k // 2:], k // 2, d, d - 1, v1 - v0)
    m = finish((a.phi + b.phi) / 2, masks, k, d, d - 1, v1 - v0)
    return m, a, b


def summarize_cost(est, b):
    slots = len(est.masks)
    unique = len(np.unique(est.masks))
    return slots, unique, b * slots + b + 1


def live_eval(scorer, x, bg, method, k, seed, explainer=None, v0=None):
    """Fresh, single-instance path. Warm baseline setup may be reused, no case outputs cached."""
    if method == 'kernel':
        if explainer is None:
            explainer = RankCheckedKernel(scorer, bg, link='identity')
        return kernel(explainer, x, k, seed)
    if v0 is None:
        v0, v1 = fresh_edges(scorer, x, bg)
    else:
        v1 = float(scorer(x[None])[0])
    evaluate = lambda ids: direct(scorer, x, bg, ids)
    if method == 'leverage':
        return leverage(evaluate, v0, v1, len(x), k, seed)
    if method == 'permutation':
        return permutation(evaluate, v0, v1, len(x), k, seed)[0]
    raise ValueError(method)
