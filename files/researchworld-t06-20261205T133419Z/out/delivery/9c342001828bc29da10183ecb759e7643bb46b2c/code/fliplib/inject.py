"""E9: injection budgets. The adversary *adds* votes (unbounded supply) to observed (pair, home) groups; the claim is false
when its margin <= 0 after an exact refit.  Classes of allowed groups:
  any      every observed group (any pair of models, any outcome);
  target   groups in which a model of the claim takes part (A for top-1/top-k; A or B for "A above B");
  h2h      (pair claims only) the head-to-head groups of A and B.
The solver is greedy with refit (batch = 25% of the first-order units still needed, then the last batch is bisected);
the result is a verified witness, i.e. an upper bound on the smallest injection, like k* for removal."""
import numpy as np
from . import bt
from .bt import Y
from .flip import EPS


def allowed_groups(d, claim, kind):
    G = d.G
    if kind == "any":
        return np.ones(G, bool)
    if hasattr(claim, "B"):
        models = {claim.A, claim.B}
    else:
        models = {claim.A}
    inv = np.isin(d.ga, list(models)) | np.isin(d.gb, list(models))
    if kind == "target":
        return inv
    if kind == "h2h":
        assert hasattr(claim, "B")
        return np.isin(d.ga, [claim.A, claim.B]) & np.isin(d.gb, [claim.A, claim.B])
    raise ValueError(kind)


def margin_of(d, lam, s0, N0, x, claim, beta0):
    s = s0 + x @ Y
    N = N0 + x.sum(1)
    beta = bt.fit(d, s, N, lam, beta0)
    return claim.margin(beta, d.K)[0], beta


def greedy_inject(d, counts, lam, claim, kind, batch_frac=0.25, max_iter=200, cap_total=None):
    """Returns (k, x) with x the G x 3 integer additions; k = inf when the allowed groups cannot flip the claim (or cap_total hit)."""
    s0, N0 = bt.sN(np.asarray(counts, float))
    allow = allowed_groups(d, claim, kind)
    if not allow.any():
        return np.inf, None
    beta = bt.fit(d, s0, N0, lam)
    x = np.zeros((d.G, 3))
    cap_total = cap_total or 50 * N0.sum()
    for it in range(max_iter):
        s = s0 + x @ Y
        N = N0 + x.sum(1)
        beta, p, H = bt.fit_state(d, s, N, lam, beta)
        g, grad = claim.margin(beta, d.K)
        if g <= EPS:
            return x.sum(), x
        u = np.linalg.solve(H, grad)
        a = d.xdot(u)
        val = -a[:, None] * (Y[None, :] - p[:, None])          # first-order margin decrease per added unit
        val[~allow] = -np.inf
        g0, o0 = np.unravel_index(np.argmax(val), val.shape)
        v = val[g0, o0]
        if v <= 0:
            return np.inf, None
        need = g / v
        b = max(1, int(np.ceil(batch_frac * need)))
        if x.sum() + b > cap_total:
            return np.inf, None
        x2 = x.copy(); x2[g0, o0] += b
        if margin_of(d, lam, s0, N0, x2, claim, beta)[0] <= EPS:   # last batch: smallest b that flips
            lo, hi = 0, b
            while hi - lo > 1:
                mid = (lo + hi) // 2
                x3 = x.copy(); x3[g0, o0] += mid
                if margin_of(d, lam, s0, N0, x3, claim, beta)[0] <= EPS:
                    hi = mid
                else:
                    lo = mid
            x[g0, o0] += hi
            return x.sum(), x
        x = x2
    return np.inf, None


def verify_inject(d, counts, lam, claim, x):
    """from-scratch refit (beta0 = 0) of the injected counts: claim must be false; additions are integers >= 0"""
    assert (x >= 0).all() and np.allclose(x, np.round(x))
    s0, N0 = bt.sN(np.asarray(counts, float))
    return margin_of(d, lam, s0, N0, x, claim, None)[0] <= EPS
