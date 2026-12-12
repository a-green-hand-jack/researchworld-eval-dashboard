"""Pool, splits, replay optimizers (selection procedures) and effective-K diagnostics.

A Pool is a cached correctness matrix X (N questions x C configs, uint8) with generator labels, per-config demo
question indices (leakage) and the demo reservoir R. Real arm: N=1000 MMLU-Pro questions, C=160 configs.
Synthetic arm: same interface (see synth.py). All randomness comes from an explicit numpy Generator.

Split convention (one replication): S = search set (size n; contains the reservoir R when the generator is
demo-based), T = truth block = pool minus S minus R (the fresh questions) -- or, when Pool.tb is set (poolspec suffix #tb=300), a FIXED
truth block of questions never used for search, the same for every replication (the live arm's design). Pool weights w implement the
blocked pool bootstrap: S is drawn with probability proportional to w, truth means are w-weighted on T.
"""
import numpy as np
from dataclasses import dataclass, field


@dataclass
class Pool:
    X: np.ndarray                 # (N, C) uint8 correctness
    gen: np.ndarray               # (C,) generator label
    demos: list                   # per config: list of pool question indices used as demos
    R: np.ndarray                 # reservoir (demo source) question indices
    names: list = field(default_factory=list)
    sim: np.ndarray = None        # (C, C) similarity used by locality-weighted proposals (greedy)
    meta: dict = field(default_factory=dict)
    tb: np.ndarray = None         # optional FIXED truth block (question indices): S is drawn outside it and the truth is the accuracy on it

    @property
    def N(self): return self.X.shape[0]

    def cands(self, g): return np.where(self.gen == g)[0]


_ALW = {}


def _allowed(pool):
    k = id(pool)
    if k not in _ALW:
        m = np.ones(pool.N, bool); m[pool.R] = False
        if pool.tb is not None: m[pool.tb] = False
        _ALW[k] = np.flatnonzero(m)
    return _ALW[k]


def draw_split(pool, n, rng, demo_gen, w=None):
    """Return S (n indices) and T (truth indices). demo_gen: S must contain the reservoir R."""
    N = pool.N
    allowed = _allowed(pool)
    if w is None:
        if demo_gen:
            rest = rng.choice(allowed, n - len(pool.R), replace=False)
            S = np.concatenate([pool.R, rest])
        else:
            S = rng.choice(allowed, n, replace=False)
    else:
        # weighted sampling without replacement (Gumbel top-n) among allowed questions with w>0
        wa = w[allowed]
        keys = np.where(wa > 0, np.log(np.maximum(wa, 1e-300)) + rng.gumbel(size=len(allowed)), -np.inf)
        k = n - len(pool.R) if demo_gen else n
        S = allowed[np.argsort(-keys)[:k]]
        if demo_gen: S = np.concatenate([pool.R, S])
    return S


_TOT = {}


def _totals(pool, w):
    key = (id(pool), None if w is None else id(w))
    if key not in _TOT:
        _TOT.clear()
        ww = np.ones(pool.N) if w is None else np.asarray(w, dtype=np.float64)
        ww = ww.copy(); ww[pool.R] = 0.0            # reservoir never belongs to the truth block
        if pool.tb is not None: keep = np.zeros(pool.N, bool); keep[pool.tb] = True; ww[~keep] = 0.0   # fixed truth block: only it counts
        _TOT[key] = (ww, ww @ pool.X, ww.sum())
    return _TOT[key]


def fresh(pool, c, S, w=None, excl=None):
    """Fresh accuracy of config(s) c on the truth block T = pool minus S minus R (w-weighted under the pool
    bootstrap), computed from totals: (sum over allowed - sum over S) / (weight allowed - weight S).
    excl: further question indices removed from T (e.g. an additional report set)."""
    ww, tot, W = _totals(pool, w)
    idx = S if excl is None else np.concatenate([S, excl])
    x = pool.X[idx][:, c].astype(np.float64)
    wi = ww[idx]
    num = tot[c] - (wi[:, None] * x).sum(0) if x.ndim == 2 else tot[c] - (wi * x).sum()
    return num / (W - wi.sum())


def argmax_tb(v, rng):
    m = v.max(); idx = np.flatnonzero(v >= m - 1e-12)
    return int(idx[0] if len(idx) == 1 else rng.choice(idx))


@dataclass
class Trace:
    cfgs: np.ndarray        # evaluated config indices, in evaluation order
    Y: np.ndarray           # (n, k) correctness on S (NaN where not evaluated), column j <-> cfgs[j]
    sel: int                # selected config (index into pool columns)
    selcol: int             # its column in Y
    rounds: int = 1


def run_rs(pool, S, cand, K, rng):
    K = min(K, len(cand))
    cfgs = rng.choice(cand, K, replace=False)
    Y = pool.X[S][:, cfgs].astype(np.float64)
    j = argmax_tb(Y.mean(0), rng)
    return Trace(cfgs, Y, int(cfgs[j]), j, 1)


def run_sh(pool, S, cand, K, rng):
    """Successive halving: S split into chunks (one per round); survivors are scored on the next chunk and the
    better half (by cumulative score) survives. The finalist has been scored on every chunk."""
    K = min(K, len(cand))
    cfgs = rng.choice(cand, K, replace=False)
    nr = max(1, int(np.ceil(np.log2(K)))) if K > 1 else 1
    perm = rng.permutation(len(S)); chunks = np.array_split(perm, nr)
    Y = np.full((len(S), K), np.nan)
    alive = np.arange(K); tot = np.zeros(K); cnt = np.zeros(K)
    for r, ch in enumerate(chunks):
        Y[np.ix_(ch, alive)] = pool.X[S[ch]][:, cfgs[alive]]
        tot[alive] += np.nansum(Y[np.ix_(ch, alive)], 0); cnt[alive] += len(ch)
        if r < nr - 1 and len(alive) > 1:
            sc = tot[alive] / cnt[alive]
            keep = max(1, int(np.ceil(len(alive) / 2)))
            order = np.argsort(-(sc + 1e-9 * rng.random(len(sc))))
            alive = alive[order[:keep]]
    sc = np.where(cnt > 0, tot / np.maximum(cnt, 1), -1.0)
    sc[np.setdiff1d(np.arange(K), alive)] = -1.0
    j = int(alive[np.argmax(sc[alive])])
    return Trace(cfgs, Y, int(cfgs[j]), j, nr)


def run_greedy(pool, S, cand, K, rng, rounds=4, beta=6.0):
    """Adaptive hill-climb: start from a random config; each round proposes B=ceil((K-1)/rounds) unevaluated configs
    with probability proportional to exp(beta*sim(c, best)); all proposals are scored on S; best-so-far moves."""
    K = min(K, len(cand))
    if K == 1: return run_rs(pool, S, cand, 1, rng)
    B = int(np.ceil((K - 1) / rounds))
    cur = int(rng.choice(cand)); ev = [cur]
    Yc = {cur: pool.X[S][:, cur].astype(np.float64)}
    best = cur; bs = Yc[cur].mean(); nrounds = 0
    while len(ev) < K:
        left = np.setdiff1d(cand, ev)
        b = min(B, K - len(ev), len(left))
        if b <= 0: break
        sim = pool.sim[best, left] if pool.sim is not None else np.zeros(len(left))
        p = np.exp(beta * (sim - sim.max())); p /= p.sum()
        prop = rng.choice(left, b, replace=False, p=p)
        for c in prop:
            Yc[int(c)] = pool.X[S][:, c].astype(np.float64); ev.append(int(c))
        for c in prop:
            s = Yc[int(c)].mean()
            if s > bs + 1e-12: best, bs = int(c), s
        nrounds += 1
    cfgs = np.array(ev); Y = np.stack([Yc[c] for c in ev], 1)
    return Trace(cfgs, Y, best, ev.index(best), nrounds + 1)


def run_qaware(pool, S, cand, K, rng, rounds=4):
    """Question-aware proposer (boosting-style, stays inside the fixed candidate set): start from a random config; each round
    picks B=ceil((K-1)/rounds) unevaluated configs with the highest correctness on the search questions the incumbent (best so far)
    got wrong (ties broken at random), scores them on S, and the best-so-far moves. Uses only S."""
    K = min(K, len(cand))
    if K == 1: return run_rs(pool, S, cand, 1, rng)
    B = int(np.ceil((K - 1) / rounds))
    cur = int(rng.choice(cand)); ev = [cur]
    XS = pool.X[S].astype(np.float64)
    best = cur; bs = XS[:, cur].mean(); nrounds = 0
    while len(ev) < K:
        left = np.setdiff1d(cand, ev)
        b = min(B, K - len(ev), len(left))
        if b <= 0: break
        wrong = XS[:, best] < 0.5
        sc = XS[wrong][:, left].mean(0) if wrong.any() else XS[:, left].mean(0)
        order = np.lexsort((rng.random(len(left)), -sc))
        prop = left[order[:b]]
        for c in prop: ev.append(int(c))
        for c in prop:
            s = XS[:, c].mean()
            if s > bs + 1e-12: best, bs = int(c), s
        nrounds += 1
    cfgs = np.array(ev); Y = XS[:, cfgs]
    return Trace(cfgs, Y, best, ev.index(best), nrounds + 1)


PROCS = {"rs": run_rs, "sh": run_sh, "greedy": run_greedy, "qaware": run_qaware}


def k_eff(Y):
    """Effective number of configs: participation ratio of the correlation matrix of the question-level
    scores after removing the question mean across configs (the shared difficulty). K for iid, ->1 for exchangeable copies."""
    if Y.shape[1] < 2 or np.isnan(Y).any(): return float(Y.shape[1])
    Z = Y - Y.mean(1, keepdims=True)
    sd = Z.std(0)
    ok = sd > 1e-9
    if ok.sum() < 2: return 1.0
    C = np.corrcoef(Z[:, ok].T)
    ev = np.clip(np.linalg.eigvalsh(C), 0, None)
    return float(ev.sum() ** 2 / (ev ** 2).sum())


def spread_noise(Y):
    """Estimated true spread/noise ratio: sd of config means (bias-corrected for sampling noise) over the
    per-config sampling SE. Uses paired residuals so the shared question difficulty cancels."""
    n, K = Y.shape
    if K < 2 or np.isnan(Y).any(): return np.nan
    m = Y.mean(0); dm = m - m.mean()
    Z = Y - Y.mean(1, keepdims=True)
    se2 = (Z ** 2).sum(0) / (n * (n - 1)) * (K / (K - 1))
    tau2 = max(0.0, (dm ** 2).sum() / (K - 1) - se2.mean())
    return float(np.sqrt(tau2 / se2.mean())) if se2.mean() > 0 else np.nan
