"""Model splits (source models / test models). The model is the exchangeable unit.

interp_family : hold out whole organisations (random order) until >= frac of the models are held out
extrap_topk   : test = the k strongest models by full-benchmark accuracy, source = all others
                (every test model is stronger than every source model by construction)
bp_extrap     : the published code's extrapolation split: source = weakest 50%, test = strongest 30%
bp_interp     : the published code's interpolation split: random 25% of models are test (no grouping)
"""
import numpy as np


def topk_size(M):
    return int(min(max(10, round(0.2 * M)), 100))


def extrap_topk(acc, k=None):
    M = len(acc); k = k or topk_size(M)
    order = np.argsort(acc, kind="stable")
    return order[:M - k], order[M - k:]


def bp_extrap(acc):
    M = len(acc); order = np.argsort(acc, kind="stable")
    return order[: int(0.5 * M)], order[-int(0.3 * M):]


def bp_interp(M, rng, frac=0.25):
    perm = rng.permutation(M); k = int(frac * M)
    return np.sort(perm[k:]), np.sort(perm[:k])


def interp_family(groups, rng, frac=0.25):
    M = len(groups)
    ug = np.unique(groups); rng.shuffle(ug)
    test = np.zeros(M, bool)
    for g in ug:
        if test.sum() >= frac * M: break
        m = groups == g
        if test.sum() + m.sum() > 1.5 * frac * M and test.sum() > 0:   # skip very large orgs once we have some
            continue
        test |= m
    return np.where(~test)[0], np.where(test)[0]
