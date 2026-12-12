"""P3: insertion of fabricated votes in which the target (the lower model j of the claim "i above j", 'boost',
or the upper model i LOSING, 'demote') wins.  One inserted vote = one unit of budget, outcome always win for
the target (no ties).  The inserted vote's position covariate c is chosen by the adversary (+-1) in the
adversary-chosen variant and drawn at random (+-1) in the platform-like variant.
Every k is verified by an exact refit on the data plus the inserted votes (an upper bound k* <=)."""
import numpy as np
from . import bt
from .bt import Votes


def _aug(V, ins):
    """ins: list of (opp, c, count, target_is_winner_first) -> Votes with extra rows (cluster dropped)."""
    if not ins:
        return V
    ii, jj, yy, cc = [V.i], [V.j], [V.y], [V.c]
    for (t, o, c, n) in ins:
        ii.append(np.full(n, t)); jj.append(np.full(n, o)); yy.append(np.ones(n)); cc.append(np.full(n, float(c)))
    return Votes(np.concatenate(ii), np.concatenate(jj), np.concatenate(yy), np.concatenate(cc), V.P, V.names, None, V.use_cov)


def _gap_after(V, a, beta0, ins):
    Va = _aug(V, ins)
    return float(a @ bt.fit(Va, beta0=beta0)), Va


def greedy_insert(V, beta_hat, i, j, mode="boost", kmax=None, frac=0.3):
    """Adversary-chosen opponent. Returns k (None if > kmax), list of (target, opp, c, count)."""
    a = bt.pair_vec(V.P, i, j)
    tgt = j if mode == "boost" else None
    kmax = kmax or V.N // 3
    ins, beta, k = [], beta_hat, 0
    cs = (1.0, -1.0) if V.use_cov else (0.0,)
    while True:
        if float(a @ beta) <= 0:
            return k, ins
        if k >= kmax:
            return None, ins
        Va = _aug(V, ins)
        _, H = bt.grad_hess(Va, beta, Va.y, np.ones(Va.N))
        u = np.linalg.solve(H, a)
        best = (-np.inf, None)
        for o in range(V.P):
            for c in cs:
                if mode == "boost":
                    if o == j: continue
                    t, op = j, o                      # j beats o
                else:
                    if o == i: continue
                    t, op = o, i                      # o beats i
                e = beta[t] - beta[op] + (beta[V.P] * c if V.use_cov else 0.0)
                p = 1.0 / (1.0 + np.exp(-e))
                g = -(1 - p) * (u[t] - u[op] + (u[V.P] * c if V.use_cov else 0.0))
                if g > best[0]:
                    best = (g, (t, op, c))
        g, (t, op, c) = best
        if g <= 0:
            return None, ins
        rem = float(a @ beta)
        b = max(1, int(frac * np.ceil(rem / g)))
        b = min(b, kmax - k)

        def trial(m):
            return _gap_after(V, a, beta, ins + [(t, op, c, m)])

        gp, _ = trial(b)
        if gp <= 0:
            lo, hi = 0, b
            while hi - lo > 1:
                m = (lo + hi) // 2
                if trial(m)[0] <= 0: hi = m
                else: lo = m
            return k + hi, ins + [(t, op, c, hi)]
        ins = ins + [(t, op, c, b)]
        k += b
        beta = bt.fit(_aug(V, ins), beta0=beta)


def platform_insert(V, beta_hat, i, j, mode="boost", R=10, seed=0, kmax=None):
    """Platform-like: opponents drawn from the target's observed matchup frequencies, c random +-1.
    k* per random sequence = smallest prefix length reversing the claim (exact refit); returns array of k (nan: > kmax)."""
    a = bt.pair_vec(V.P, i, j)
    rng = np.random.default_rng(seed)
    t = j if mode == "boost" else i
    kmax = kmax or V.N // 3
    touch_t = (V.i == t) | (V.j == t)
    opp = np.where(V.i[touch_t] == t, V.j[touch_t], V.i[touch_t])
    ks = np.full(R, np.nan)
    for r in range(R):
        seq_o = rng.choice(opp, kmax); seq_c = rng.choice([1.0, -1.0], kmax) if V.use_cov else np.zeros(kmax)

        def gap(k):
            ii = np.full(k, t) if mode == "boost" else seq_o[:k]
            jj = seq_o[:k] if mode == "boost" else np.full(k, t)
            # 'boost': t beats opp; 'demote': opp beats t=i -> i is j-side with y=1 for opp: use (opp, t)
            Va = Votes(np.concatenate([V.i, ii]), np.concatenate([V.j, jj]), np.concatenate([V.y, np.ones(k)]),
                       np.concatenate([V.c, seq_c[:k]]), V.P, V.names, None, V.use_cov)
            return float(a @ bt.fit(Va, beta0=beta_hat))
        lo, hi = 0, 1
        while hi <= kmax and gap(hi) > 0:
            lo, hi = hi, hi * 2
        if hi > kmax:
            hi = kmax
            if gap(hi) > 0: continue
        while hi - lo > 1:
            m = (lo + hi) // 2
            if gap(m) <= 0: hi = m
            else: lo = m
        ks[r] = hi
    return ks
