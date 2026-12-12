"""Probability audit, ridge decoder, finite-population moments, policy tuning."""
from dataclasses import dataclass
from itertools import accumulate

import numpy as np
from scipy.linalg import solve

from splits import equal_group_weights

ALPHAS = (10., 1., .1)
TOL = 1e-13


def k_grid(b):
    return 0, b // 4, b // 2


def pivot_anchors(x, max_k):
    """Truncated pivoted Gram–Schmidt, original item order breaks numerical ties."""
    a = np.asarray(x, dtype=np.float64, order='F')
    z = a - a.mean(axis=0)
    norms = np.einsum('ij,ij->j', z, z)
    q = np.empty((len(x), max_k), order='F')
    k_rank = 0
    picked = []
    for _ in range(max_k):
        j = np.flatnonzero(norms >= norms.max() - 1e-10)[0]
        v = z[:, j].copy()
        qq = q[:, :k_rank]
        for _ in range(2):
            v -= qq @ (qq.T @ v)
        norm = np.linalg.norm(v)
        if norm > 1e-10:
            v /= norm
            q[:, k_rank] = v
            k_rank += 1
            norms -= (v @ z) ** 2
        else:
            norms[np.isfinite(norms)] = 0.
        picked.append(j)
        norms[j] = -np.inf
    return np.array(picked, dtype=int)


@dataclass(frozen=True)
class Ridge:
    mean: np.ndarray
    anchor_mean: np.ndarray
    coef: np.ndarray

    def predict(self, bits):
        if not self.coef.size:
            return np.broadcast_to(self.mean, (len(bits), len(self.mean)))
        return np.clip(self.mean + (bits - self.anchor_mean) @ self.coef, 0, 1)


class RidgePath:
    def __init__(self, x, max_k):
        self.anchors = pivot_anchors(x, max_k)
        self.mean = x.mean(axis=0)
        z = x[:, self.anchors] - self.mean[self.anchors]
        self.cross = z.T @ (x - self.mean)
        self.gram = z.T @ z

    def decoder(self, k, alpha):
        co = (solve(self.gram[:k, :k] + alpha * np.eye(k), self.cross[:k], assume_a='pos')
              if k else np.empty((0, len(self.mean))))
        return Ridge(self.mean, self.mean[self.anchors[:k]], co)


def impute(bits, prediction, anchors):
    return (bits.sum(axis=1) + prediction.sum(axis=1) - prediction[:, anchors].sum(axis=1)) / prediction.shape[1]


@dataclass(frozen=True)
class Audit:
    anchors: np.ndarray
    strata: tuple
    n: np.ndarray
    N: int

    @property
    def pop(self):
        return np.array([len(g) for g in self.strata])

    @property
    def risk_weights(self):
        return (self.pop / self.N)**2 * (1 - self.n / self.pop) / self.n

    @property
    def boundaries(self):
        return (0, *accumulate(self.n))

    def sample(self, priorities):
        out = []
        for g, n in zip(self.strata, self.n):
            chosen = np.argpartition(priorities[:, g], n - 1, axis=1)[:, :n]
            out.append(np.sort(g[chosen], axis=1))
        return np.concatenate(out, axis=1)

    def estimate(self, known, sampled, panels, pred=None):
        """Known (T,K); sampled (T, draw, b-K); indices in stratum-major order.

        Return raw score (draw,T), and if pred supplied raw + its residual correction.
        Pred can be 1 x items for a genuinely shared offset; columns are the item population.
        """
        if sampled.shape[2] != self.n.sum() or known.shape[1] != len(self.anchors):
            raise ValueError('Unexpected observed bits')
        raw = np.broadcast_to(known.sum(axis=1) / self.N, sampled.shape[:2][::-1]).copy()
        delta = np.zeros((len(panels), pred.shape[0] if pred is not None else 1))
        for h, (start, end) in enumerate(zip(self.boundaries, self.boundaries[1:])):
            w = self.pop[h] / self.N
            raw += w * sampled[:, :, start:end].mean(axis=2).T
            if pred is not None:
                delta += w * (pred[:, self.strata[h]].mean(axis=1)
                              - pred[:, panels[:, start:end]].mean(axis=2).T)
        return raw, delta


def design(mean, anchors, b):
    N = len(mean)
    rest = np.setdiff1d(np.arange(N), anchors, assume_unique=True)
    sorted_items = rest[np.argsort(mean[rest], kind='stable')]
    strata = tuple(np.array_split(sorted_items, min(4, len(rest))))
    pop = np.array([len(g) for g in strata])
    audit_count = b - len(anchors)
    n = np.minimum(pop, 2)
    if not n.sum() <= audit_count <= pop.sum():
        raise ValueError(f'Infeasible b={b}, k={len(anchors)}, N={N}')
    expected = audit_count * pop / pop.sum()
    for _ in range(audit_count - n.sum()):
        h = np.argmax(np.where(n < pop, expected - n, -np.inf))
        n[h] += 1
    return Audit(np.asarray(anchors), strata, n, N)


def centered(values, strata, n, weights):
    for g, nh, w in zip(strata, n, weights):
        if len(g) == nh:
            continue
        z = values[:, g].astype(float, copy=False)
        yield g, (z - z.mean(axis=1, keepdims=True)) * np.sqrt(w / (len(g) - 1))


def moments(audit, y, p):
    """Row vectors (R_raw, weighted Cov(y,p), weighted Var(p))."""
    out = np.zeros((len(y), 3))
    for (g, yy), (_, pp) in zip(centered(y, audit.strata, audit.n, audit.risk_weights),
                              centered(p, audit.strata, audit.n, audit.risk_weights)):
        out[:, 0] += np.einsum('ij,ij->i', yy, yy)
        out[:, 1] += (yy * pp).sum(axis=1)
        out[:, 2] += np.einsum('ij,ij->i', pp, pp)
    return out


def risk(moment, beta):
    return np.maximum(0, moment[..., 0] - 2 * beta * moment[..., 1] + beta**2 * moment[..., 2])


def tune_beta(moment):
    return float(np.clip(moment[1] / moment[2], 0, 1)) if moment[2] > 1e-15 else 0.


def gap_moments(audit, y, p, i, j):
    """Exact moments of pair differences via three weighted Gram matrices."""
    T = len(y)
    gg = np.zeros((3, T, T))
    for (_, yy), (_, pp) in zip(centered(y, audit.strata, audit.n, audit.risk_weights),
                              centered(p, audit.strata, audit.n, audit.risk_weights)):
        gg[0] += yy @ yy.T
        qq = yy @ pp.T
        gg[1] += (qq + qq.T) / 2
        gg[2] += pp @ pp.T
    return (gg[:, i, i] + gg[:, j, j] - 2 * gg[:, i, j]).T


def inner_tune(x, groups, inner, budgets):
    """Out-of-fold exact candidate score risk; per-group weight independent of fold."""
    global_weights = equal_group_weights(groups)
    pools = {(b, k, a): np.zeros(3) for b in budgets for k in k_grid(b) for a in (ALPHAS if k else (0.,))}
    prior = {(b, k): np.zeros(3) for b in budgets for k in k_grid(b)}
    imputation = {(b, a): 0. for b in budgets for a in ALPHAS}
    for tr, val in inner:
        y = x[val]
        ybar = y.mean(axis=1)
        w = global_weights[val]
        model = RidgePath(x[tr], max(budgets))
        means = model.mean[None, :]
        predictions = {}
        for k in sorted(set(budgets) | {k for b in budgets for k in k_grid(b)}):
            bits = y[:, model.anchors[:k]]
            for a in (ALPHAS if k else (0.,)):
                p = model.decoder(k, a).predict(bits)
                if k in budgets:
                    imputation[k, a] += w @ ((impute(bits, p, model.anchors[:k]) - ybar)**2)
                for b in budgets:
                    if k in k_grid(b):
                        d = predictions.get((b, k))
                        if d is None:
                            d = design(model.mean, model.anchors[:k], b)
                            predictions[b, k] = d
                            prior[b, k] += w @ moments(d, y, means)
                        pools[b, k, a] += w @ moments(d, y, p)
    plans = {}
    for b in budgets:
        options = []
        base_risk = float(prior[b, 0][0])
        policy = dict(k=0, alpha=0., beta=0., inner_risk=base_risk, literal=True)
        for k in k_grid(b):
            pa = prior[b, k]
            prior_beta = tune_beta(pa)
            best = None
            candidates = []
            for a in (ALPHAS if k else (0.,)):
                m = pools[b, k, a]
                beta = tune_beta(m)
                obj = float(risk(m, beta))
                candidate = dict(k=k, alpha=a, beta=beta, inner_risk=obj,
                                 literal=False, inner_moments=m.tolist())
                candidates.append(candidate)
                if best is None or obj < best['inner_risk'] - TOL:
                    best = candidate
            if best['inner_risk'] < policy['inner_risk'] - TOL:
                policy = best
            options.append(dict(**best, prior_beta=prior_beta, inner_prior_risk=float(risk(pa, prior_beta)),
                                inner_raw_risk=float(pa[0]), alternatives=candidates))
        alpha = min(ALPHAS, key=lambda a: (round(imputation[b, a], 13), -a))
        plans[b] = dict(budget=b, policy={k: v for k, v in policy.items() if k != 'inner_moments'},
                        inner_strat_risk=base_risk, audits=options, full_alpha=alpha,
                        inner_impute_mse={str(a): float(imputation[b, a]) for a in ALPHAS})
    return plans
