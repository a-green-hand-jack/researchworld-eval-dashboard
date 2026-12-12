"""Flip-budget search.  k* for conclusion "a above b" (Delta = theta_a - theta_b > 0) is the minimum number of
votes that must be changed (removed / flipped) so that the refit has Delta < 0.  Every witness returned here
has been verified by a full from-scratch refit, so its size is an UPPER BOUND on k*; nothing here is a lower bound.
"""
import numpy as np
import bt

PERT = ("remove", "flip", "add")


def _apply(n, c, b, mode):
    n[c] -= b
    if mode == "flip":
        n[c ^ 2 if c % 3 != 1 else c] += b if c % 3 != 1 else 0   # 3p+0 <-> 3p+2 ; tie classes never flipped


def _partner(c):
    return c + 2 if c % 3 == 0 else c - 2


def apply_change(n, c, b, mode):
    if mode == "add":
        n[c] += b
        return
    n[c] -= b
    if mode == "flip":
        n[_partner(c)] += b


def _r(bd, ch, cvec, mode):
    r_rem, r_flip, _ = bt.influences(bd, ch.n, ch.th, cvec, ch.Hinv)
    if mode == "add":
        return -r_rem          # adding one more vote of the class is the opposite of removing one (first order)
    return r_rem if mode == "remove" else r_flip


def greedy(bd, th, a, b, mode="remove", eta=0.0, max_votes=None, lookahead=0, rng=None, noise=0.0):
    """Greedy with refit after every step (batched geometrically when eta > 0).
    lookahead=L: evaluate the L best first-order candidates by exact refit and take the best.
    noise>0: random restarts - candidate scores are perturbed by Gumbel noise (relative scale).
    Returns dict(k, x (change counts per class), ok)."""
    cvec = bt.contrast(bd, a, b)
    ch = bt.Chord(bd, bd.n, th)
    x = np.zeros_like(bd.n)
    k = 0
    max_votes = int(bd.N) if max_votes is None else max_votes
    steps = 0
    while True:
        delta = cvec @ ch.th
        if delta < 0:
            break
        if k >= max_votes:
            return dict(k=np.inf, x=x, ok=False)
        r = _r(bd, ch, cvec, mode)
        avail = np.ones(len(ch.n), bool) if mode == "add" else ch.n > 0
        score = np.where(avail & (r > 0), r, -np.inf)
        if not np.isfinite(score).any():
            return dict(k=np.inf, x=x, ok=False)
        if noise > 0:
            sc = np.where(np.isfinite(score), np.log(np.maximum(score, 1e-300)) + noise * rng.gumbel(size=score.size), -np.inf)
            c = int(np.argmax(sc))
        elif lookahead > 1:
            cand = np.argsort(-score)[:lookahead]
            best, bd_ = None, np.inf
            for cc in cand:
                if not np.isfinite(score[cc]):
                    continue
                ch2 = bt.Chord.__new__(bt.Chord)
                ch2.__dict__.update(ch.__dict__)
                ch2.n = ch.n.copy(); ch2.th = ch.th.copy()
                apply_change(ch2.n, cc, 1, mode)
                ch2.refit()
                d2 = cvec @ ch2.th
                if d2 < bd_:
                    best, bd_ = cc, d2
            c = int(best)
        else:
            c = int(np.argmax(score))
        bsz = 1
        if eta > 0:
            bsz = max(1, int(eta * delta / score[c]))
        bsz = int(bsz if mode == "add" else min(bsz, ch.n[c]))
        apply_change(ch.n, c, bsz, mode)
        x[c] += bsz
        k += bsz
        steps += 1
        if ch.refit() >= 4 or steps % 25 == 0:
            ch.refresh()
    # verify from scratch
    th_f = bt.fit(bd, ch.n)
    if cvec @ th_f >= 0:                           # stale-chord error: continue with exact state
        return greedy_continue(bd, ch, x, a, b, mode, k)
    return dict(k=float(k), x=x, ok=True)


def greedy_continue(bd, ch, x, a, b, mode, k):
    cvec = bt.contrast(bd, a, b)
    for _ in range(50):
        ch.th = bt.fit(bd, ch.n, ch.th); ch.refresh()
        if cvec @ ch.th < 0:
            return dict(k=float(k), x=x, ok=True)
        r = _r(bd, ch, cvec, mode)
        score = np.where((ch.n > 0) & (r > 0), r, -np.inf)
        c = int(np.argmax(score)); apply_change(ch.n, c, 1, mode); x[c] += 1; k += 1
    return dict(k=np.inf, x=x, ok=False)


def witness_ok(bd, x, a, b, mode):
    """Independent check: apply the change vector x to the data and refit from scratch."""
    n = bd.n.copy()
    if mode == "add":
        return bool(bt.fit(bd, n + x)[a] - bt.fit(bd, n + x)[b] < 0)
    if (x > n + 1e-9).any():
        return False
    n -= x
    if mode == "flip":
        part = np.zeros_like(n)
        for c in np.where(x > 0)[0]:
            part[_partner(c)] += x[c]
        n += part
    th = bt.fit(bd, n)
    return bool(th[a] - th[b] < 0)


def prune(bd, x, a, b, mode, th_hat):
    """Try to give back changed votes (smallest first-order value first) while the conclusion stays reversed."""
    cvec = bt.contrast(bd, a, b)
    ch = bt.Chord(bd, bd.n, th_hat)
    r_rem, r_flip, _ = bt.influences(bd, bd.n, th_hat, cvec)
    r = r_rem if mode == "remove" else r_flip
    x = x.copy()
    n_cur = bd.n.copy()
    n_cur -= x
    if mode == "flip":
        for c in np.where(x > 0)[0]:
            n_cur[_partner(c)] += x[c]
    ch = bt.Chord(bd, n_cur, bt.fit(bd, n_cur, th_hat))
    for c in np.argsort(r):
        while x[c] > 0:
            n_try = ch.n.copy()
            n_try[c] += 1
            if mode == "flip":
                n_try[_partner(c)] -= 1
                if n_try[_partner(c)] < 0:
                    break
            th = bt.fit(bd, n_try, ch.th)
            if cvec @ th < 0:
                x[c] -= 1
                ch.n, ch.th = n_try, th
                ch.refresh()
            else:
                break
    return x


def fixed_point(bd, th_hat, a, b, mode, m, iters=25):
    """Top-m votes by influence evaluated at the refit that already removed the current set; iterate.
    Returns (delta_after, x)."""
    cvec = bt.contrast(bd, a, b)
    ch = bt.Chord(bd, bd.n, th_hat)
    r_rem, r_flip, _ = bt.influences(bd, bd.n, th_hat, cvec)
    r = r_rem if mode == "remove" else r_flip
    x = None
    best = (np.inf, None)
    for it in range(iters):
        # choose top-m classes at current fit: take the m best votes from class pool at ORIGINAL counts
        score = np.where((bd.n > 0) & (r > 0), r, -np.inf)
        o = np.argsort(-score)
        o = o[np.isfinite(score[o])]
        x2 = np.zeros_like(bd.n)
        left = m
        for c in o:
            t = min(left, bd.n[c]); x2[c] = t; left -= t
            if left <= 0:
                break
        n2 = bd.n - x2
        if mode == "flip":
            for c in np.where(x2 > 0)[0]:
                n2[_partner(c)] += x2[c]
        th2 = bt.fit(bd, n2, ch.th)
        d = cvec @ th2
        if d < best[0]:
            best = (d, x2)
        if x is not None and np.array_equal(x2, x):
            break
        x = x2
        ch.n, ch.th = n2, th2
        ch.refresh()
        rr, rf, _ = bt.influences(bd, bd.n, th2, cvec)   # influence evaluated at the perturbed fit, over original pool
        r = rr if mode == "remove" else rf
    return best


def fixed_point_search(bd, th_hat, a, b, mode, k_hi):
    """Smallest m <= k_hi for which the fixed-point set reverses the conclusion (bisection)."""
    lo, hi = 1, int(k_hi)
    best_x = None
    while lo < hi:
        mid = (lo + hi) // 2
        d, x = fixed_point(bd, th_hat, a, b, mode, mid)
        if d < 0:
            hi, best_x = mid, x
        else:
            lo = mid + 1
    d, x = fixed_point(bd, th_hat, a, b, mode, hi)
    if d < 0:
        return float(hi), x
    return np.inf, None


def random_null(bd, th_hat, a, b, mode, m, reps, rng):
    """Random removal / flip of m votes (uniform over votes, without replacement): distribution of the
    refit Delta, and the fraction of draws that reverse the conclusion."""
    if m <= 0:
        return np.array([bt.fit(bd, bd.n, th_hat)[a] - bt.fit(bd, bd.n, th_hat)[b]])
    out = []
    cls = np.arange(len(bd.n))
    elig = bd.n.copy()
    if mode == "flip":
        elig[1::3] = 0
    p = elig / elig.sum()
    for _ in range(reps):
        x = rng.multivariate_hypergeometric(elig.astype(int), min(int(m), int(elig.sum())))
        n2 = bd.n - x
        if mode == "flip":
            for c in np.where(x > 0)[0]:
                n2[_partner(c)] += x[c]
        th = bt.fit(bd, n2, th_hat)
        out.append(th[a] - th[b])
    return np.array(out)


def exact_min(bd, a, b, mode, kmax, th_hat=None):
    """Exact minimum number of changes (enumeration of all count vectors up to kmax; small boards only).
    Batched Newton over candidate vectors.  Returns k or np.inf if > kmax."""
    cvec = bt.contrast(bd, a, b)
    cls = [c for c in range(len(bd.n)) if bd.n[c] > 0 and not (mode == "flip" and c % 3 == 1)]
    th0 = bt.fit(bd, bd.n) if th_hat is None else th_hat
    for m in range(1, kmax + 1):
        X = _compositions(len(cls), m, np.array([bd.n[c] for c in cls]))
        if len(X) == 0:
            continue
        for lo in range(0, len(X), 20000):
            Xs = X[lo:lo + 20000]
            N = np.tile(bd.n, (len(Xs), 1))
            for j, c in enumerate(cls):
                N[:, c] -= Xs[:, j]
                if mode == "flip":
                    N[:, _partner(c)] += Xs[:, j]
            d = _batched_delta(bd, N, th0, cvec)
            if (d < 0).any():
                return float(m)
    return np.inf


def _compositions(k, m, caps):
    """All integer vectors x of length k with sum m and 0<=x<=caps."""
    out = []
    def rec(i, left, cur):
        if i == k - 1:
            if left <= caps[i]:
                out.append(cur + [left])
            return
        for t in range(min(left, int(caps[i])) + 1):
            rec(i + 1, left - t, cur + [t])
    rec(0, m, [])
    return np.array(out, dtype=float).reshape(-1, k)


def _batched_delta(bd, N, th0, cvec, iters=40):
    B = N.shape[0]
    TH = np.tile(th0, (B, 1))
    n3 = N.reshape(B, bd.P, 3)
    npair = n3.sum(2)
    s = n3[:, :, 1] * 0.5 + n3[:, :, 2]
    R = np.diag(bd.ridge)
    for _ in range(iters):
        p = bt.sigmoid(TH @ bd.D.T)
        g = (s - npair * p) @ bd.D - TH * bd.ridge
        wt = npair * p * (1 - p)
        H = np.einsum("bp,pk,pl->bkl", wt, bd.D, bd.D) + R
        step = np.linalg.solve(H, g[:, :, None])[:, :, 0]
        TH = TH + step
        if np.abs(step).max() < 1e-11:
            break
    return TH @ cvec


def strong(bd, th, a, b, mode, k_s2, rng, restarts=20):
    """S3: the strongest search used (pre-registered): lookahead greedy, fixed-point bisection, 20 noisy restarts,
    each followed by pruning.  Returns (k, x) of the smallest verified witness found (never larger than S2's if given)."""
    best = (np.inf, None)
    def consider(k, x):
        nonlocal best
        if x is None or not np.isfinite(k):
            return
        x = prune(bd, x, a, b, mode, th)
        if witness_ok(bd, x, a, b, mode) and x.sum() < best[0]:
            best = (float(x.sum()), x)
    g = greedy(bd, th, a, b, mode, lookahead=5)
    consider(g["k"], g["x"] if g["ok"] else None)
    hi = int(min(k_s2, best[0])) if np.isfinite(min(k_s2, best[0])) else int(bd.N)
    kf, xf = fixed_point_search(bd, th, a, b, mode, hi)
    consider(kf, xf)
    for _ in range(restarts):
        g = greedy(bd, th, a, b, mode, rng=rng, noise=0.3)
        consider(g["k"], g["x"] if g["ok"] else None)
    return best
