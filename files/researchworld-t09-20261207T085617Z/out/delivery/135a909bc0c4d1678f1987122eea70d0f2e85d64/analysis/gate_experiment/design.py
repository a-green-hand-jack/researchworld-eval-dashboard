"""Randomization, exposure probabilities, and exact two-world calculations."""
from functools import lru_cache
import numpy as np
from scipy.special import logsumexp, ndtr
from scipy.stats import binom
from .graphs import rng

Q = .75
LN2 = np.log(2)


@lru_cache(maxsize=20000)
def log_count_pmf(weights):
    """Log law of sum_j weights[j]*Bernoulli_j(.5); weights are positive integers."""
    if not weights:
        return np.zeros(1)
    if weights[0] == weights[-1] == 1:
        return binom.logpmf(np.arange(len(weights)+1), len(weights), .5)
    # Factor out unit multiplicities (common in both public topologies).
    single = weights.count(1)
    p = log_count_pmf((1,)*single)
    for w in weights[single:]:
        q = np.full(len(p)+w, -np.inf)
        q[:len(p)] = p
        q[w:] = np.logaddexp(q[w:], p)
        p = q - LN2
    p.flags.writeable = False
    return p


def ramp(k, d):
    return (np.maximum(5*k-4*d, 0) - np.maximum(d-5*k, 0))/(2*d)


@lru_cache(maxsize=20000)
def _summarize_pmf(weights, own):
    d = sum(weights) + own
    part = log_count_pmf(weights)
    frac = -LN2 + logsumexp(part[max(0,(3*d+3)//4-own):])
    total = log_count_pmf(tuple(sorted(weights+(own,))) if own else weights)
    h = ramp(np.arange(d+1), d)
    p = np.exp(total)
    pooled_active = float(p @ (h != 0))
    pooled_second = float(p @ h**2)
    # Gated upper-tail second moment given own=1. By complement symmetry,
    # it equals the combined two-arm unconditional gated moment.
    lower_cut = np.maximum(ramp(np.arange(len(part))+own, d), 0)
    prob_own_high = float(np.exp(part) @ (lower_cut != 0))
    moment_own_high = float(np.exp(part) @ lower_cut**2)
    return frac, -(len(weights)+1)*LN2, pooled_active, pooled_second, prob_own_high, moment_own_high


class Design:
    def __init__(self, graph, name):
        self.graph = graph
        self.name = name
        self.labels = graph.labels[name]
        self.k_labels = int(self.labels.max()+1)
        self.cut = (3*graph.d+3)//4
        rows = []
        for i, degree in enumerate(graph.d):
            if name == 'node':
                rows.append(_summarize_pmf((1,)*degree, 0))
            else:
                nb = graph.a.indices[graph.a.indptr[i]:graph.a.indptr[i+1]]
                keys, counts = np.unique(self.labels[nb], return_counts=True)
                own_mask = keys == self.labels[i]
                own = int(counts[own_mask].item()) if np.any(own_mask) else 0
                rows.append(_summarize_pmf(tuple(sorted(counts[~own_mask].tolist())), own))
        (self.log_frac, self.log_full, self.pooled_active, self.pooled_second,
         self.gated_active, self.gated_second) = np.asarray(rows).T
        assert np.isfinite(self.log_frac).all() and np.all(self.log_frac >= self.log_full-1e-9)
        assert np.all(self.log_frac <= -LN2+1e-9)

    def draw(self, phase, replay):
        # Aligned and label-shuffled partitions share label coins (not Y); node and
        # cluster coin streams are independent, but all designs share exogenous noise.
        g = rng(phase, self.graph.key, replay, 'node' if self.name == 'node' else 'cluster')
        z = g.integers(2, size=self.k_labels)[self.labels]
        return z, self.graph.a @ z

    def extremes(self, z, k, full=False):
        cut = self.graph.d if full else self.cut
        return (z == 1) & (k >= cut), (z == 0) & (k <= self.graph.d-cut)

    def metadata(self):
        return dict(log10_max_weight_full=float(-self.log_full.min()/np.log(10)),
                    log10_max_weight_frac=float(-self.log_frac.min()/np.log(10)),
                    min_log_propensity_full=float(self.log_full.min()),
                    min_log_propensity_frac=float(self.log_frac.min()),
                    zero_propensity_full=int(np.isneginf(self.log_full).sum()),
                    zero_propensity_frac=int(np.isneginf(self.log_frac).sum()),
                    expected_n_full_total=float(2*np.exp(logsumexp(self.log_full))),
                    expected_n_frac_total=float(2*np.exp(logsumexp(self.log_frac))),
                    iid_log10_noise_mse_floor_full=float((LN2+logsumexp(-self.log_full)
                                                         -2*np.log(self.graph.n))/np.log(10)))

    def exact_overlap_floor(self, pair):
        amp, active, moment = tail_spec(self, pair)
        second = np.sum(amp**2 * moment)
        activations = np.sum(np.where(amp != 0, active, 0))
        return dict(gap=float(np.broadcast_to(amp, (self.graph.n,)).mean()),
                    expected_active=float(activations), expected_squared_shift=float(second),
                    union_floor=float(max(0, 1 - activations)), jensen_floor=float(2*ndtr(-np.sqrt(second)/2)))


def tail_spec(design, pair):
    g = design.graph
    if pair == 'high':
        return .7*g.high, design.pooled_active, design.pooled_second
    if pair == 'uniform':
        return .7*g.high.mean(), design.pooled_active, design.pooled_second
    if pair == 'gated':
        return .7, design.gated_active, design.gated_second
    if pair == 'pooled':
        return .7, design.pooled_active, design.pooled_second
    raise ValueError(pair)


def tail_draw(design, z, k, pair):
    amp = tail_spec(design, pair)[0]
    h = ramp(k, design.graph.d)
    if pair == 'gated':
        h = np.where(z == 1, np.maximum(h, 0), np.minimum(h, 0))
    shift = amp*h
    count = int(np.count_nonzero(shift))
    distance = float(np.linalg.norm(shift))
    return shift, dict(active=count, active_high=int(np.count_nonzero(shift[design.graph.high])),
                       distance=distance, overlap=float(2*ndtr(-distance/2)), no_activation=count == 0)


def realized_support(design, z, k, s):
    """Outcome-free manipulation checks; means/exposure SD are within this wave."""
    d = design.graph.d
    count_lower, count_upper = 5*k < d, 5*k > 4*d
    values = dict(treated=int(z.sum()), exposure_mean=float(np.mean((s+1)/2)),
                  exposure_sd=float(np.std(s)/2), pooled_active=int(np.sum(count_lower | count_upper)))
    for a in (0, 1):
        arm = z == a
        values[f'arm{a}_n'] = int(arm.sum())
        values[f'arm{a}_low_tail'] = int(np.count_nonzero(arm & count_lower))
        values[f'arm{a}_high_tail'] = int(np.count_nonzero(arm & count_upper))
        values[f'arm{a}_exposure_mean'] = float(np.mean((s[arm]+1)/2)) if arm.any() else None
        values[f'arm{a}_exposure_sd'] = float(np.std(s[arm])/2) if arm.any() else None
    return values
