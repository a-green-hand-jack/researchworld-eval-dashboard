"""The common readout, fixed-/changing-target designs, and exact objective audit."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np

CRITERIA = ('pooled', 'mean', 'max')
POOL_PRIOR = 20.
GROUP_PRIOR = 20.
FLOOR = 1e-4
ACQ = ('pooled', 'mean', 'max', 'popular', 'diverse', 'random')


def shrink_weight(n, prior):
    return n / (n + prior)


def pair_moment(x, mu):
    observed = np.isfinite(x).astype(np.int64)
    n = observed.T @ observed
    z = np.where(observed, x-mu, 0.)
    sums = z.T @ z
    q = np.divide(sums, n, out=np.zeros_like(sums), where=n > 0)
    return q, n


def project(m, scale):
    """Positive definite in correlation-scaled coordinates, then restore units."""
    r = m / scale[:, None] / scale[None, :]
    lam, v = np.linalg.eigh((r + r.T)/2)
    fixed = ((v * np.maximum(lam, FLOOR)) @ v.T) * scale[:, None] * scale[None, :]
    return fixed, int((lam < FLOOR).sum())


@dataclass
class Fit:
    mu: np.ndarray
    median: np.ndarray
    C: np.ndarray
    counts: np.ndarray
    groups: dict
    pool_floored: int


def fit_moments(x, groups):
    """All statistics refer to rows in x; caller guarantees nonempty columns."""
    assert (np.isfinite(x).sum(axis=0) > 0).all()
    mu, med = np.nanmean(x, axis=0), np.nanmedian(x, axis=0)
    Q, counts = pair_moment(x, mu)
    scale = np.sqrt(np.maximum(Q.diagonal(), .01))
    C0 = shrink_weight(counts, POOL_PRIOR)*Q
    np.fill_diagonal(C0, scale**2)
    C, floored = project(C0, scale)
    fitted = {}
    for g in sorted(np.unique(groups)):
        ix = groups == g
        if ix.sum() >= 10:
            q, n = pair_moment(x[ix], mu)
            w = shrink_weight(n, GROUP_PRIOR)
            G, n_floor = project(w*q+(1.-w)*C, scale)
            fitted[g] = (G, n, int(ix.sum()), n_floor)
    return Fit(mu, med, C, counts, fitted, floored)


def select_scenarios(fit, P, T):
    keep, details = [], []
    ix = np.ix_(P, P if T is None else T)
    offdiag = np.asarray(P)[:, None] != np.asarray(P if T is None else T)[None, :]
    if not np.any(offdiag):
        return (), []
    for g, (_, n, rows, n_floor) in fit.groups.items():
        counts = n[ix][offdiag]
        coverage = float(np.mean(counts >= 5))
        if coverage >= .5:
            keep.append(g)
        details.append(dict(training_group=g, rows=rows, fraction_pairs_ge5=coverage, eligible=coverage >= .5,
                            min_joint=int(counts.min()), median_joint=float(np.median(counts)),
                            mean_group_weight=float(shrink_weight(counts, GROUP_PRIOR).mean()),
                            eigenvalues_floored=n_floor))
    return tuple(keep), details


def affine_weights(C, S, T):
    S, T = list(S), list(T)
    return np.linalg.solve(C[np.ix_(S, S)], C[np.ix_(S, T)]).T if S else np.zeros((len(T), 0))


def residual(C, S, T):
    B = np.zeros((len(T), len(C)))
    B[np.arange(len(T)), T] = 1.
    B[:, S] = -affine_weights(C, S, T)
    return B


def state_risk(B, moments):
    return np.einsum('...ij,ij->...', moments @ B.T, B.T) / B.shape[0]


def panel_risk(fit, S, T, scenarios):
    B = residual(fit.C, S, T)
    quantities = state_risk(B, np.stack([fit.C]+[fit.groups[g][0] for g in scenarios]))
    return tuple(float(x) for x in quantities)


def scores_for_objectives(risks):
    pooled, *scenario = risks
    if len(scenario) < 3:
        return (pooled, pooled, pooled)
    return (pooled, .5*(pooled + float(np.mean(scenario))), .5*(pooled + max(scenario)))


def target_set(P, T, S):
    return tuple(T) if T is not None else tuple(int(j) for j in P if j not in S)


def greedy(fit, P, T, scenarios, max_k):
    """Each greedy step minimizes one training criterion; exact ties settle lexically."""
    fallback = len(scenarios) < 3
    moments = np.stack([fit.C]+[fit.groups[g][0] for g in scenarios])
    cache = {}
    out = {}
    for ix, criterion in enumerate(CRITERIA):
        if ix and fallback:
            out[criterion] = out['pooled']
            continue
        S = []
        for _ in range(max_k):
            choices = []
            for j in P:
                j = int(j)
                if j in S:
                    continue
                D = tuple(sorted(S + [j]))
                if D not in cache:
                    B = residual(fit.C, D, target_set(P, T, D))
                    cache[D] = scores_for_objectives(state_risk(B, moments))
                choices.append((cache[D][ix], j))
            _, best = min(choices)
            S.append(best)
        out[criterion] = tuple(S)
    return out


def diverse(fit, P, max_k):
    """Largest (mean) absolute-correlation medoid, then max-min distance."""
    d = np.sqrt(fit.C.diagonal())
    similarity = np.minimum(np.abs(fit.C / d[:,None] / d[None,:]), 1.)
    if not max_k:
        return ()
    S = [max(P, key=lambda j: (np.mean(similarity[j, P]), -j))]
    while len(S) < max_k:
        S.append(min((j for j in P if j not in S), key=lambda j: (np.max(similarity[j, S]), j)))
    return tuple(map(int, S))


def exact_audit(fit, P, T, scenarios, k, greedy_panels):
    rows = []
    panels = list(combinations(P, k))
    objective = np.asarray([scores_for_objectives(panel_risk(fit, S, target_set(P,T,S), scenarios)) for S in panels])
    for j, name in enumerate(CRITERIA):
        chosen = tuple(sorted(greedy_panels[name][:k]))
        score = objective[panels.index(chosen), j]
        best = int(np.argmin(objective[:, j]))
        value = objective[best, j]
        ties = np.isclose(objective[:, j], value, rtol=1e-10, atol=1e-10)
        rows.append(dict(selector=name, k=k, n_subsets=len(panels), n_optimal=int(ties.sum()),
                         greedy_objective=float(score), exact_objective=float(value), gap=float(score-value),
                         greedy_panel=list(chosen), exact_panel=list(panels[best])))
    return rows


def subset_groups(x, panel):
    """Return index blocks sharing the same obtained-score subset, including empty."""
    if not panel:
        return [(np.arange(len(x)), ())]
    patterns, inverse = np.unique(np.isfinite(x[:, panel]), axis=0, return_inverse=True)
    return [(np.flatnonzero(inverse == i), tuple(p for p, yes in zip(panel, pat) if yes))
            for i, pat in enumerate(patterns)]


def predict_affine(fit, x, panel, T, blocks=None):
    pred = np.empty((len(x), len(T)))
    for ii, A in subset_groups(x, panel) if blocks is None else blocks:
        W = affine_weights(fit.C, A, T)
        pred[ii] = fit.mu[list(T)] + (x[np.ix_(ii, A)]-fit.mu[list(A)]) @ W.T
    return pred
