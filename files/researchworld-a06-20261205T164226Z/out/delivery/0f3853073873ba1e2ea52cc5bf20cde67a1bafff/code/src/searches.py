"""Search procedures over a pool of configs.  Each returns a Trace:
   E     : np.ndarray of evaluated config ids (pool index)
   obs   : bool [len(E), n]  which (config,item) outcomes were observed
   sel   : index into E of the selected (reported) config
Outcomes are R[E][:, S] (0/1 floats).  The trace is all a reporting protocol may use (tool-agnostic)."""
import numpy as np
from dataclasses import dataclass

@dataclass
class Trace:
    E: np.ndarray
    obs: np.ndarray      # [|E|, n] bool
    X: np.ndarray        # [|E|, n] float outcomes (0 where unobserved)
    sel: int
    adaptive: bool = False

def _argmax_tie(rng, v):
    m = np.flatnonzero(v >= v.max() - 1e-12)
    return m[rng.integers(len(m))] if len(m) > 1 else m[0]

def random_search(rng, R, S, K):
    """R: [Kp, N] pool matrix; S: item indices (search set). K configs drawn uniformly w/o replacement, each scored on all of S."""
    E = rng.choice(R.shape[0], size=min(K, R.shape[0]), replace=False)
    X = R[np.ix_(E, S)].astype(np.float64)
    sel = _argmax_tie(rng, X.mean(1))
    return Trace(E, np.ones_like(X, bool), X, sel)

def successive_halving(rng, R, S, K, fracs=(0.25, 0.5, 1.0), keep=(1 / 3, 1 / 3)):
    """K random configs; rung r scores survivors on the first fracs[r]*n items (nested, random order of S);
    top `keep` survive.  Winner = best of the last rung (scored on all n items).  Eliminated configs have partial traces."""
    n = len(S)
    E = rng.choice(R.shape[0], size=min(K, R.shape[0]), replace=False)
    Sp = rng.permutation(S)
    Xfull = R[np.ix_(E, Sp)].astype(np.float64)
    obs = np.zeros(Xfull.shape, bool)
    alive = np.arange(len(E))
    for r, f in enumerate(fracs):
        m = int(round(f * n))
        obs[np.ix_(alive, np.arange(m))] = True
        sc = Xfull[alive, :m].mean(1)
        if r < len(fracs) - 1:
            k = max(1, int(np.ceil(keep[r] * len(alive))))
            top = np.argsort(-(sc + 1e-9 * rng.random(len(sc))))[:k]
            alive = alive[top]
    j = alive[_argmax_tie(rng, Xfull[alive].mean(1))]
    return Trace(E, obs, Xfull * obs, j, adaptive=True)

def adaptive_proposal(rng, R, S, K, F, tau=0.35, init=4):
    """Adaptive search over the cached pool: next candidate drawn with probability ~ exp(sim(cand, current best)/tau)
    among unevaluated configs (the candidate set depends on search outcomes).  F: [Kp, d] unit-norm config features."""
    Kp = R.shape[0]
    K = min(K, Kp)
    ev = list(rng.choice(Kp, size=init, replace=False))
    sc = [R[c, S].mean() for c in ev]
    left = np.ones(Kp, bool); left[ev] = False
    while len(ev) < K:
        b = ev[int(np.argmax(sc))]
        sim = F @ F[b]
        w = np.exp((sim - sim[left].max()) / tau) * left
        c = rng.choice(Kp, p=w / w.sum())
        ev.append(c); sc.append(R[c, S].mean()); left[c] = False
    E = np.array(ev)
    X = R[np.ix_(E, S)].astype(np.float64)
    return Trace(E, np.ones_like(X, bool), X, _argmax_tie(rng, X.mean(1)), adaptive=True)
