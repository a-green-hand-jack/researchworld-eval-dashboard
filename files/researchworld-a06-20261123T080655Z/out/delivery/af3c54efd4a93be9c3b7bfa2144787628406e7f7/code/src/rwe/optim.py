"""Optimiser simulators. Each takes the outcome matrix of the search questions for the whole menu, Yd [n, M], plus the
config ids it may evaluate, and returns an outcome log: Yobs [n, K] with NaN where a pair was not evaluated, and the
index (into the log columns) of the config it returns."""
import numpy as np


def _argmax_tb(s, rng):
    m = np.nanmax(s)
    ties = np.flatnonzero(s >= m - 1e-12)
    return int(ties[rng.integers(len(ties))]) if len(ties) > 1 else int(ties[0])


def random_search(Yd, cfgs, rng):
    """Evaluate every sampled config on all n questions; return the best."""
    Yc = Yd[:, cfgs]
    return Yc.astype(np.float64), _argmax_tb(Yc.mean(0), rng), np.asarray(cfgs)


def successive_halving(Yd, cfgs, rng, eta=2):
    """Minibatch successive halving on the K sampled configs: rung r evaluates the survivors on nested question
    subsets of size n / eta^(R-r) (R = number of rungs); the best-on-the-last-rung config is returned.
    The log is ragged (NaN where a pair was never evaluated)."""
    n, K = Yd.shape[0], len(cfgs)
    R = max(int(np.ceil(np.log(K) / np.log(eta))), 1)
    perm = rng.permutation(n)
    Yobs = np.full((n, K), np.nan)
    alive = np.arange(K)
    for r in range(R + 1):
        nr = int(round(n / eta ** (R - r))) if r < R else n
        nr = max(nr, 1)
        rows = perm[:nr]
        for c in alive:
            Yobs[rows, c] = Yd[rows, cfgs[c]]
        if r == R or len(alive) == 1:
            break
        sc = np.nanmean(Yobs[np.ix_(perm[:nr], alive)], axis=0)
        keep = max(int(np.ceil(len(alive) / eta)), 1)
        order = np.argsort(-sc + 1e-9 * rng.random(len(alive)))
        alive = alive[order[:keep]]
    # make sure the last rung used all n questions for the survivors
    sc = np.nanmean(Yobs[:, alive], axis=0)
    # survivors were evaluated on n questions only if the last rung reached R; handle early stop
    for c in alive:
        Yobs[:, c] = Yd[:, cfgs[c]]
    sc = Yobs[:, alive].mean(0)
    sel = int(alive[_argmax_tb(sc, rng)])
    return Yobs, sel, np.asarray(cfgs)


def greedy_local(Yd, cfgs, rng, attrs, p_restart=0.15):
    """Adaptive local search on the structured menu with a budget of K = len(cfgs) evaluated configs (each on all n
    questions). Start at c0 (id 0); repeatedly evaluate a not-yet-evaluated neighbour of the incumbent (a config that
    differs in at most one of the attributes instruction / number of demos / format), move to it if its score is higher;
    with probability p_restart (or when the neighbourhood is exhausted) evaluate a uniformly random config instead.
    Returns the log of the visited configs (complete on all n questions), the index of the best and the visited ids."""
    n, M = Yd.shape[0], Yd.shape[1]
    K = len(cfgs)
    vis, sc = [0], [Yd[:, 0].mean()]
    inc = 0
    seen = {0}
    while len(vis) < K:
        nb = [j for j in range(M) if j not in seen and (attrs[j] != attrs[vis[inc]]).sum() <= 1]
        if nb and rng.random() > p_restart:
            j = int(rng.choice(nb))
        else:
            rest = [j for j in range(M) if j not in seen]
            j = int(rng.choice(rest))
        seen.add(j); vis.append(j); sc.append(Yd[:, j].mean())
        if sc[-1] > sc[inc]:
            inc = len(vis) - 1
    vis = np.asarray(vis)
    Yc = Yd[:, vis].astype(np.float64)
    sc = np.asarray(sc)
    return Yc, _argmax_tb(sc, rng), vis
