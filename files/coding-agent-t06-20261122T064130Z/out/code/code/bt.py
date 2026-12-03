"""Bradley-Terry leaderboards on aggregated comparison counts, plus certified adversarial
modification search (drop / relabel / insert) based on influence-function linearisation + exact refits.

Representation
--------------
A leaderboard is a set of "types" t = (a, b, h): model a vs model b (a < b by convention) with an optional
covariate h in {-1, 0, 1} (home advantage; zero for every type unless used). Each type carries counts
C[t] = (n_win_a, n_tie, n_win_b).  The BT linear predictor is eta_t = theta_a - theta_b + gamma * h_t.
Response y in {1, 0.5, 0}; ties count as half a win (the standard fractional-response BT likelihood).
Ridge prior: -lam/2 * ||theta||^2 (gamma unpenalised) keeps the MLE finite and identifiable.
"""
import numpy as np
from dataclasses import dataclass, field

Y_VALUES = np.array([1.0, 0.5, 0.0])  # outcome index 0 = a wins, 1 = tie, 2 = b wins


def sigmoid(x):
    return 0.5 * (1.0 + np.tanh(0.5 * x))


@dataclass
class Board:
    """Aggregated comparison data for one leaderboard."""
    names: list
    A: np.ndarray            # type -> model index a
    B: np.ndarray            # type -> model index b  (a < b)
    H: np.ndarray            # type -> covariate (0 if unused)
    C: np.ndarray            # (T, 3) counts
    use_gamma: bool = False
    clusters: np.ndarray = None   # optional (K, T, 3) per-cluster counts (for cluster bootstrap)
    X: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        self.M = len(self.names)
        self.T = len(self.A)
        self.P = self.M + (1 if self.use_gamma else 0)
        X = np.zeros((self.T, self.P))
        r = np.arange(self.T)
        X[r, self.A] = 1.0
        X[r, self.B] = -1.0
        if self.use_gamma:
            X[:, self.M] = self.H
        self.X = X
        self.C = np.asarray(self.C, dtype=float)

    @property
    def n(self):
        return int(round(self.C.sum()))


def board_from_comparisons(df, a_col='a', b_col='b', y_col='y', h_col=None, cluster_col=None,
                           names=None, use_gamma=False, drop_ties=False, full_types=True):
    """df: one row per comparison; y in {1, 0.5, 0} = score of a. Returns Board."""
    import pandas as pd
    if names is None:
        names = sorted(set(df[a_col]).union(df[b_col]))
    idx = {m: i for i, m in enumerate(names)}
    a = df[a_col].map(idx).to_numpy()
    b = df[b_col].map(idx).to_numpy()
    y = df[y_col].to_numpy(dtype=float)
    h = df[h_col].to_numpy(dtype=float) if h_col else np.zeros(len(df))
    swap = a > b
    a2 = np.where(swap, b, a)
    b2 = np.where(swap, a, b)
    y2 = np.where(swap, 1.0 - y, y)
    h2 = np.where(swap, -h, h)
    keep = a2 != b2
    a2, b2, y2, h2 = a2[keep], b2[keep], y2[keep], h2[keep]
    oc = np.where(y2 == 1.0, 0, np.where(y2 == 0.5, 1, 2))
    if drop_ties:
        k = oc != 1
        a2, b2, h2, oc = a2[k], b2[k], h2[k], oc[k]
    key = (a2.astype(np.int64) * len(names) + b2) * 3 + (h2.astype(np.int64) + 1)
    M_ = len(names)
    if full_types:
        ia, ib = np.triu_indices(M_, 1)
        hs = (-1, 0, 1) if use_gamma else (0,)
        extra = np.concatenate([(ia.astype(np.int64) * M_ + ib) * 3 + (h + 1) for h in hs])
        allkeys = np.union1d(key, extra)
    else:
        allkeys = np.unique(key)
    uk = allkeys
    inv = np.searchsorted(uk, key)
    T = len(uk)
    C = np.zeros((T, 3))
    np.add.at(C, (inv, oc), 1)
    A = (uk // 3) // len(names)
    B = (uk // 3) % len(names)
    H = (uk % 3) - 1
    clusters = None
    if cluster_col is not None:
        cl = df[cluster_col].to_numpy()[keep]
        if drop_ties:
            cl = cl[k]
        ucl, cinv = np.unique(cl, return_inverse=True)
        clusters = np.zeros((len(ucl), T, 3))
        np.add.at(clusters, (cinv, inv, oc), 1)
    return Board(list(names), A, B, H.astype(float), C, use_gamma=use_gamma, clusters=clusters)


def fit(board, C=None, lam=1e-3, x0=None, tol=1e-10, maxit=100):
    """Penalised MLE. Returns params (theta [+gamma]). C overrides board.C (counts of a modified dataset)."""
    C = board.C if C is None else C
    X = board.X
    N = C.sum(1)
    S = C[:, 0] + 0.5 * C[:, 1]
    P, M = board.P, board.M
    pen = np.zeros(P)
    pen[:M] = lam
    w = np.zeros(P) if x0 is None else x0.copy()

    def obj(w):
        eta = X @ w
        # log p = -softplus(-eta), log(1-p) = -softplus(eta)
        return float(np.sum(-S * np.logaddexp(0, -eta) - (N - S) * np.logaddexp(0, eta)) - 0.5 * np.sum(pen * w * w))

    f = obj(w)
    for _ in range(maxit):
        p = sigmoid(X @ w)
        g = X.T @ (S - N * p) - pen * w
        Hm = (X * (N * p * (1 - p))[:, None]).T @ X + np.diag(pen)
        step = np.linalg.solve(Hm, g)
        t = 1.0
        while True:
            w_new = w + t * step
            f_new = obj(w_new)
            if f_new >= f - 1e-12 or t < 1e-6:
                break
            t *= 0.5
        w, f_old, f = w_new, f, f_new
        if np.max(np.abs(t * step)) < tol:
            break
    return w


def hessian(board, w, C=None, lam=1e-3):
    C = board.C if C is None else C
    N = C.sum(1)
    p = sigmoid(board.X @ w)
    pen = np.zeros(board.P)
    pen[:board.M] = lam
    return (board.X * (N * p * (1 - p))[:, None]).T @ board.X + np.diag(pen)


def ranking(w, M):
    return np.argsort(-w[:M], kind='stable')


def se_gap(Hinv, i, j):
    d = np.zeros(Hinv.shape[0]); d[i] = 1; d[j] = -1
    return float(np.sqrt(d @ Hinv @ d))


# ---------------------------------------------------------------------------------------------
# Modification operations.  A modification is a (T,3)-matrix of count *changes* applied to C.
# unit ops:  ('drop', t, y)           : remove one comparison of type t with outcome y
#            ('relabel', t, y, y2)    : change outcome y -> y2 for one comparison of type t
#            ('insert', t, y)         : add one comparison of type t with outcome y
# ---------------------------------------------------------------------------------------------

def unit_gains(board, w, Hinv, i, j, C, op, allow_tie_insert=True, allowed=None):
    gain, cap, desc = _unit_gains(board, w, Hinv, i, j, C, op, allow_tie_insert)
    if allowed is not None:
        gain = np.where(allowed[desc[:, 0]], gain, -np.inf)
    return gain, cap, desc


def _unit_gains(board, w, Hinv, i, j, C, op, allow_tie_insert=True):
    """First-order reduction in gap Delta = theta_i - theta_j per unit op.

    Returns list of arrays describing candidate unit ops:
    each candidate = (gain[T,3 or more], capacity[T,3 ...], op-descriptor).  Implemented as a flat table:
    returns (gains, caps, desc) with desc rows (t, y, y2) and caps = number of available units (inf for insert).
    """
    P = board.P
    d = np.zeros(P); d[i] = 1.0; d[j] = -1.0
    v = Hinv @ d
    u = board.X @ v                       # (T,) leverage of type t on the gap
    N = C.sum(1)
    p = sigmoid(board.X @ w)
    T = board.T
    tt = np.repeat(np.arange(T), 3)
    yy = np.tile(np.arange(3), T)
    yv = Y_VALUES[yy]
    if op == 'drop':
        gain = u[tt] * (yv - p[tt])
        cap = C[tt, yy]
        desc = np.stack([tt, yy, yy], 1)
        return gain, cap, desc
    if op == 'relabel':
        # for every (t, y) keep only the best target outcome y2 != y
        best_g = np.full(3 * T, -np.inf); best_y2 = np.zeros(3 * T, dtype=int)
        for y2 in range(3):
            m = yy != y2
            g = np.full(3 * T, -np.inf)
            g[m] = u[tt[m]] * (yv[m] - Y_VALUES[y2])
            upd = g > best_g
            best_g[upd] = g[upd]; best_y2[upd] = y2
        return best_g, C[tt, yy].astype(float), np.stack([tt, yy, best_y2], 1)
    if op == 'insert':
        ys = [0, 2] + ([1] if allow_tie_insert else [])
        gs, cs, ds = [], [], []
        for y2 in ys:
            gain = u * (p - Y_VALUES[y2])
            gs.append(gain); cs.append(np.full(T, np.inf)); ds.append(np.stack([np.arange(T), np.full(T, y2), np.full(T, y2)], 1))
        return np.concatenate(gs), np.concatenate(cs), np.concatenate(ds)
    raise ValueError(op)


def apply_units(C, op, desc_rows, counts):
    """Return a modified copy of C. desc_rows: (R,3) (t,y,y2); counts: (R,) units to apply."""
    C2 = C.copy()
    for (t, y, y2), c in zip(desc_rows, counts):
        if c <= 0:
            continue
        if op == 'drop':
            C2[t, y] -= c
        elif op == 'relabel':
            C2[t, y] -= c; C2[t, y2] += c
        else:
            C2[t, y2] += c
    return C2


def select_top(gain, cap, k):
    """Greedy: take units in decreasing first-order gain, up to k units (gain>0 only). Returns (idx, counts)."""
    order = np.argsort(-gain, kind='stable')
    order = order[(gain[order] > 0) & (cap[order] > 0)]
    taken = []
    left = k
    for o in order:
        if left <= 0:
            break
        c = min(left, cap[o])
        taken.append((o, c)); left -= c
    if not taken:
        return np.array([], dtype=int), np.array([])
    idx, cnt = zip(*taken)
    return np.array(idx, dtype=int), np.array(cnt, dtype=float)


def event_reached(board, C, i, j, lam, x0):
    w = fit(board, C, lam=lam, x0=x0)
    return (w[i] - w[j] < -1e-9), w


def attack_pair(board, i, j, op, lam=1e-3, w0=None, C=None, kmax=None, max_rounds=60, pair_only=False, batch_frac=0.5):
    """Certified upper bound on the min number of unit modifications to make theta_i < theta_j (i currently above j).

    Returns dict(k_static, k_adaptive, k_ub, verified, gap, predicted_lin). Both searches are exact-refit certified:
    the returned k is the size of a concrete modification set whose refit has theta_i < theta_j.
    """
    C = board.C if C is None else C
    w0 = fit(board, C, lam=lam) if w0 is None else w0
    assert w0[i] >= w0[j] - 1e-12, "target pair must be ordered i above j"   # exact ties (gap == 0) are allowed
    Hinv = np.linalg.inv(hessian(board, w0, C, lam))
    allowed = ((board.A == i) & (board.B == j)) | ((board.A == j) & (board.B == i)) if pair_only else None
    gain, cap, desc = unit_gains(board, w0, Hinv, i, j, C, op, allowed=allowed)
    gap0 = w0[i] - w0[j]
    n = C.sum()
    if kmax is None:
        kmax = int(max(10, n))
    # first-order predicted k (sum of top gains >= gap0)
    order = np.argsort(-gain)
    cum = 0.0; kpred = 0
    for o in order:
        if gain[o] <= 0:
            break
        c = cap[o] if np.isfinite(cap[o]) else kmax
        need = (gap0 - cum) / gain[o]
        if need <= c:
            kpred += int(np.ceil(need)); cum = gap0; break
        cum += gain[o] * c; kpred += int(c)
    pred_lin = kpred if cum >= gap0 else np.inf

    # ---- static bisection on k with exact refit
    def static_event(k):
        idx, cnt = select_top(gain, cap, k)
        if len(idx) == 0:
            return False
        C2 = apply_units(C, op, desc[idx], cnt)
        ev, _ = event_reached(board, C2, i, j, lam, w0)
        return ev
    k_static = np.inf
    direct_frac = np.nan
    if not np.any(gain > 0):
        return dict(k_static=np.inf, k_adaptive=np.inf, k_ub=np.inf, pred_lin=pred_lin, gap=gap0, direct_frac=np.nan, verified=False)
    # gallop from the first-order prediction, then bisect
    g0 = int(min(max(1, pred_lin if np.isfinite(pred_lin) else 1), kmax))
    if static_event(g0):
        hi = g0; lo = g0 // 2
        while lo >= 1 and static_event(lo):
            hi = lo; lo //= 2
    else:
        lo = g0; hi = min(2 * g0, kmax)
        while hi < kmax and not static_event(hi):
            lo = hi; hi = min(2 * hi, kmax)
    if static_event(hi):
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if static_event(mid):
                hi = mid
            else:
                lo = mid
        k_static = hi
        idx_s, cnt_s = select_top(gain, cap, k_static)
        tt_s = desc[idx_s, 0]
        isdir = ((board.A[tt_s] == i) & (board.B[tt_s] == j)) | ((board.A[tt_s] == j) & (board.B[tt_s] == i))
        direct_frac = float(cnt_s[isdir].sum() / cnt_s.sum())

    # ---- adaptive batched greedy with re-linearisation
    k_adapt = np.inf
    Ccur = C.copy(); used = 0; w = w0.copy()
    for rnd in range(max_rounds):
        Hinv_c = np.linalg.inv(hessian(board, w, Ccur, lam))
        g, cp, ds = unit_gains(board, w, Hinv_c, i, j, Ccur, op, allowed=allowed)
        gapc = w[i] - w[j]
        order = np.argsort(-g, kind='stable')
        order = order[(g[order] > 0) & (cp[order] > 0)]
        if len(order) == 0:
            break
        # linear prediction of units still needed
        cum = 0.0; units = 0; plan = []
        for o in order:
            c = cp[o] if np.isfinite(cp[o]) else kmax
            need = (gapc - cum) / g[o]
            if need <= c:
                take = max(1, int(np.ceil(need))); plan.append((o, take)); units += take; cum = gapc; break
            plan.append((o, c)); units += int(c); cum += g[o] * c
        b = max(1, int(units * batch_frac))
        if used + b > kmax:
            b = kmax - used
            if b <= 0:
                break
        # take first b units from the plan order
        idx, cnt = [], []
        left = b
        for o, c in plan:
            tk = min(c, left)
            if tk > 0:
                idx.append(o); cnt.append(tk); left -= tk
            if left <= 0:
                break
        if left > 0:  # plan too short (linear prediction impossible): extend with the best remaining units
            for o in order:
                if o in idx:
                    continue
                c = cp[o] if np.isfinite(cp[o]) else left
                tk = min(c, left); idx.append(o); cnt.append(tk); left -= tk
                if left <= 0:
                    break
        idx = np.array(idx); cnt = np.array(cnt, dtype=float)
        C2 = apply_units(Ccur, op, ds[idx], cnt)
        ev, w2 = event_reached(board, C2, i, j, lam, w)
        if ev:
            # refine inside this batch by bisection on a prefix of the (ordered) units
            flat_idx = np.repeat(idx, cnt.astype(int))
            lo, hi = 0, len(flat_idx)

            def prefix_event(m):
                if m == 0:
                    return False
                sub = flat_idx[:m]
                uidx, ucnt = np.unique(sub, return_counts=True)
                C3 = apply_units(Ccur, op, ds[uidx], ucnt.astype(float))
                return event_reached(board, C3, i, j, lam, w)[0]
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if prefix_event(mid):
                    hi = mid
                else:
                    lo = mid
            k_adapt = used + hi
            break
        Ccur, w, used = C2, w2, used + b
    k_ub = min(k_static, k_adapt)
    return dict(k_static=k_static, k_adaptive=k_adapt, k_ub=k_ub, pred_lin=pred_lin, gap=gap0,
                direct_frac=direct_frac, verified=bool(np.isfinite(k_ub)))
