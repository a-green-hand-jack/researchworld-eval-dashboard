"""Flip-budget solvers for ranking claims on cell counts.

Adversary moves act on units (votes) of a cell (group g, outcome o):
  remove: delete one vote            -> ds = -y_o,      dN = -1
  flip:   relabel o -> o'            -> ds = y_o'-y_o,  dN = 0
Every witness is verified by an exact refit of the perturbed counts (`exact_margin`).
A claim is *false* (flipped) when its margin g(beta) <= 0.
"""
import numpy as np
from . import bt
from .bt import Y, sigmoid

EPS = 1e-9  # a margin <= EPS counts as 'claim false' (exact ties count as flipped)


# ----------------------------------------------------------------------------- claims
class PairClaim:
    """'A is ranked above B': margin = theta_A - theta_B."""
    kind = "pair"

    def __init__(self, A, B):
        self.A, self.B = int(A), int(B)

    def margin(self, beta, K):
        g = beta[self.A] - beta[self.B]
        grad = np.zeros_like(beta)
        grad[self.A] += 1
        grad[self.B] -= 1
        return g, grad

    def holds(self, beta, K):
        return beta[self.A] > beta[self.B]


class TopKClaim:
    """'A is among the top k' (fewer than k others have a larger score).
    margin = theta_A - (k-th largest theta of the others); optional fixed competitor set S
    (then margin = theta_A - min_{j in S} theta_j: false iff all of S are >= A)."""
    kind = "topk"

    def __init__(self, A, k, S=None):
        self.A, self.k = int(A), int(k)
        self.S = None if S is None else np.asarray(S, dtype=np.int64)

    def margin(self, beta, K):
        th = beta[:K]
        grad = np.zeros_like(beta)
        if self.S is not None:
            j = self.S[np.argmin(th[self.S])]
        else:
            others = np.delete(np.arange(K), self.A)
            j = others[np.argsort(-th[others])[self.k - 1]]
        grad[self.A] += 1
        grad[j] -= 1
        return th[self.A] - th[j], grad

    def holds(self, beta, K):
        th = beta[:K]
        return (th > th[self.A]).sum() < self.k


# ------------------------------------------------------------------------ the problem
class Instance:
    def __init__(self, design, counts, lam, adversary="remove"):
        self.d, self.C, self.lam, self.adv = design, np.asarray(counts, float), lam, adversary
        self.K, self.G = design.K, design.G
        s0, N0 = bt.sN(self.C)
        self.s0, self.N0 = s0, N0
        g_, src, ds, dN, tgt = [], [], [], [], []
        for g in range(self.G):
            for o in range(3):
                if adversary in ("remove", "both"):
                    g_.append(g); src.append(3 * g + o); ds.append(-Y[o]); dN.append(-1.0); tgt.append(-1)
                if adversary in ("flip", "both"):
                    for o2 in range(3):
                        if o2 != o:
                            g_.append(g); src.append(3 * g + o); ds.append(Y[o2] - Y[o]); dN.append(0.0); tgt.append(3 * g + o2)
        self.mg, self.msrc = np.array(g_), np.array(src)
        self.mds, self.mdN, self.mtgt = np.array(ds), np.array(dN), np.array(tgt)
        self.M = len(self.mg)
        self.cap = self.C.reshape(-1)  # per source cell
        self.beta0 = bt.fit(design, s0, N0, lam)

    # --- exact evaluation of a (possibly fractional) move vector
    def sN_of(self, m):
        s = self.s0 + np.bincount(self.mg, m * self.mds, self.G)
        N = self.N0 + np.bincount(self.mg, m * self.mdN, self.G)
        return s, N

    def exact(self, m, claim, beta_init=None):
        s, N = self.sN_of(m)
        beta = bt.fit(self.d, s, N, self.lam, self.beta0 if beta_init is None else beta_init)
        g, grad = claim.margin(beta, self.K)
        return g, beta

    def state(self, m, claim, beta_init=None):
        s, N = self.sN_of(m)
        beta, p, H = bt.fit_state(self.d, s, N, self.lam, self.beta0 if beta_init is None else beta_init)
        g, grad = claim.margin(beta, self.K)
        u = np.linalg.solve(H, grad)
        a = self.d.xdot(u)  # x_g . H^{-1} grad g
        val = -a[self.mg] * (self.mds - p[self.mg] * self.mdN)  # first-order margin decrease per unit
        return beta, g, val

    # --- capacity bookkeeping: cell usage of m must be <= cap
    def usage(self, m):
        return np.bincount(self.msrc, m, 3 * self.G)

    def best_per_cell(self, val, m=None):
        """For each source cell the best move (largest val) with room left; returns order
        (cells by decreasing value), chosen move per cell and remaining capacity."""
        used = np.zeros(3 * self.G) if m is None else self.usage(m)
        room = self.cap - used
        best_v = np.full(3 * self.G, -np.inf)
        best_m = np.full(3 * self.G, -1)
        # moves sorted by val ascending so later assignment wins with the larger val
        order = np.argsort(val)
        best_v[self.msrc[order]] = val[order]
        best_m[self.msrc[order]] = order
        ok = (room > 1e-12) & (best_v > 0)
        cells = np.where(ok)[0]
        cells = cells[np.argsort(-best_v[cells])]
        return cells, best_m, best_v, room

    # --- one-shot influence: ranking at the full-data fit
    def first_order_k(self, claim):
        beta, g, val = self.state(np.zeros(self.M), claim)
        if g <= EPS:
            return 0, None
        cells, best_m, best_v, room = self.best_per_cell(val)
        if len(cells) == 0:
            return np.inf, None
        cum = np.cumsum(room[cells] * best_v[cells])
        idx = np.searchsorted(cum, g)
        if idx >= len(cum):
            return np.inf, None
        prev = cum[idx - 1] if idx > 0 else 0.0
        kfo = (room[cells[:idx]].sum() if idx > 0 else 0.0) + (g - prev) / best_v[cells[idx]]
        return kfo, (cells, best_m, room)

    def _prefix(self, order, k):
        """integer move vector: first k units along the (cell, move, room) order"""
        cells, best_m, room = order
        m = np.zeros(self.M)
        left = k
        for c in cells:
            t = min(room[c], left)
            if t <= 0:
                break
            m[best_m[c]] = t
            left -= t
            if left <= 0:
                break
        return m

    def one_shot(self, claim):
        """Smallest k such that removing/flipping the k first-order-best units (ranking fixed at the
        full-data fit) flips the claim under exact refit. Returns (k_exact, k_first_order)."""
        kfo, order = self.first_order_k(claim)
        if order is None:
            return (0 if kfo == 0 else np.inf), kfo
        cells, best_m, room = order
        total = int(room[cells].sum())

        def flipped(k):
            return self.exact(self._prefix(order, k), claim)[0] <= EPS
        if not flipped(total):
            return np.inf, kfo
        lo = max(1, int(np.floor(kfo)))
        hi = lo
        if flipped(lo):
            hi = lo
            lo = 0
            # search downward
            step = 1
            while hi - step > 0 and flipped(hi - step):
                hi -= step
                step *= 2
            lo = max(0, hi - step)
        else:
            step = 1
            while lo + step < total and not flipped(lo + step):
                lo += step
                step *= 2
            hi = min(total, lo + step)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if flipped(mid):
                hi = mid
            else:
                lo = mid
        return hi, kfo

    # --- baseline: random supporting votes
    def random_supporting(self, claim, rng, reps=5):
        """Random adversary restricted to votes that help (positive first-order value at the full-data
        fit): units of such cells are put in uniformly random order (a flipped vote takes a uniformly
        random helpful target outcome); smallest k whose first-k prefix flips the claim under exact
        refit. Returns (median, min) over reps; inf when the helpful votes cannot flip it."""
        beta, g, val = self.state(np.zeros(self.M), claim)
        if g <= EPS:
            return 0, 0
        pos = np.where(val > 0)[0]
        if len(pos) == 0:
            return np.inf, np.inf
        src = self.msrc[pos]
        cells = np.unique(src)
        ks = []
        for _ in range(reps):
            um = []
            for c in cells:
                mv = pos[src == c]
                cnt = rng.multinomial(int(self.cap[c]), np.ones(len(mv)) / len(mv))
                um.append(np.repeat(mv, cnt))
            um = np.concatenate(um)
            rng.shuffle(um)
            total = len(um)

            def flipped(k):
                return self.exact(np.bincount(um[:k], minlength=self.M).astype(float), claim)[0] <= EPS
            if total == 0 or not flipped(total):
                ks.append(np.inf)
                continue
            lo, hi = 0, 1
            while hi < total and not flipped(hi):
                lo, hi = hi, min(total, hi * 2)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if flipped(mid):
                    hi = mid
                else:
                    lo = mid
            ks.append(hi)
        return float(np.median(ks)), float(np.min(ks))

    # --- iterative influence with exact refit
    def greedy(self, claim, batch_frac=0.25, max_iter=100000, return_m=False):
        """Repeatedly apply the best-valued units at the *current* refit. batch_frac=0 -> one unit
        per refit (greedy with refit); else batch = ceil(frac * first-order units still needed)."""
        m = np.zeros(self.M)
        beta = self.beta0
        for it in range(max_iter):
            beta, g, val = self.state(m, claim, beta)
            if g <= EPS:
                return (m.sum(), m) if return_m else m.sum()
            cells, best_m, best_v, room = self.best_per_cell(val, m)
            if len(cells) == 0:
                return (np.inf, m) if return_m else np.inf
            cum = np.cumsum(room[cells] * best_v[cells])
            idx = np.searchsorted(cum, g)
            if idx >= len(cum):
                need = room[cells].sum()
            else:
                prev = cum[idx - 1] if idx > 0 else 0.0
                need = (room[cells[:idx]].sum() if idx > 0 else 0.0) + (g - prev) / best_v[cells[idx]]
            b = 1 if batch_frac == 0 else max(1, int(np.ceil(batch_frac * need)))
            left = b
            for c in cells:
                t = min(room[c], left)
                m[best_m[c]] += t
                left -= t
                if left <= 0:
                    break
        raise RuntimeError("greedy did not converge")

    # --- continuous relaxation (Frank-Wolfe at fixed budget) + rounding
    def _fw(self, claim, B, m0, iters=60, tol=1e-9):
        m = m0.copy()
        beta = self.beta0
        g, beta = self.exact(m, claim, beta)
        for it in range(iters):
            beta_s, g, val = self.state(m, claim, beta)
            beta = beta_s
            cells, best_m, best_v, room_all = self.best_per_cell(val, None)
            s = np.zeros(self.M)
            left = B
            for c in cells:
                t = min(self.cap[c], left)
                s[best_m[c]] += t
                left -= t
                if left <= 1e-12:
                    break
            d = s - m
            # exact line search on [0,1]: golden section
            f = lambda a: self.exact(m + a * d, claim, beta)[0]
            lo, hi = 0.0, 1.0
            gr = 0.6180339887
            x1, x2 = hi - gr * (hi - lo), lo + gr * (hi - lo)
            f1, f2 = f(x1), f(x2)
            for _ in range(14):
                if f1 < f2:
                    hi, x2, f2 = x2, x1, f1
                    x1 = hi - gr * (hi - lo)
                    f1 = f(x1)
                else:
                    lo, x1, f1 = x1, x2, f2
                    x2 = lo + gr * (hi - lo)
                    f2 = f(x2)
            a = 0.5 * (lo + hi)
            gnew = f(a)
            if gnew > g - tol:
                a1 = 1.0
                if f(a1) < g - tol:
                    a, gnew = a1, f(a1)
                else:
                    break
            m = m + a * d
            if abs(g - gnew) < 1e-10:
                g = gnew
                break
            g = gnew
        g, _ = self.exact(m, claim, beta)
        return g, m

    def relax(self, claim, m_start, bisect=14):
        """Continuous relaxation warm-started at a feasible witness m_start (integer, from the
        iterative-influence search): bisect the budget B downward, Frank-Wolfe at each B, then round
        to an integer verified witness. Returns (B_cont, k_int, m_int); never worse than m_start."""
        k_hi = float(m_start.sum())
        if k_hi <= 0:
            return 0.0, 0.0, m_start
        lo, hi = 0.0, k_hi
        g_hi, m_hi = self._fw(claim, hi, m_start)
        if g_hi > EPS:
            return np.inf, np.inf, None
        for _ in range(bisect):
            mid = 0.5 * (lo + hi)
            g, m = self._fw(claim, mid, m_hi * (mid / hi))
            if g <= EPS:
                hi, m_hi = mid, m
            else:
                lo = mid
        k_int, m_int = self.round(claim, m_hi)
        return hi, k_int, m_int

    def round(self, claim, m_frac):
        """Integer witness from a fractional move vector: floor, add best-valued units one at a time
        (exact refit) until the claim is false, then try dropping units."""
        m = np.floor(m_frac + 1e-9)
        # largest fractional parts first up to the fractional mass
        frac = m_frac - m
        extra = int(round(frac.sum()))
        for j in np.argsort(-frac)[:extra]:
            if self.usage(m + np.eye(1, self.M, j).ravel())[self.msrc[j]] <= self.cap[self.msrc[j]]:
                m[j] += 1
        beta = self.beta0
        for _ in range(10000):
            g, beta = self.exact(m, claim, beta)
            if g <= EPS:
                break
            beta_, g_, val = self.state(m, claim, beta)
            cells, best_m, best_v, room = self.best_per_cell(val, m)
            if len(cells) == 0:
                return np.inf, None
            m[best_m[cells[0]]] += 1
        else:
            return np.inf, None
        # prune: drop single units while still flipped (least valuable first)
        improved = True
        while improved:
            improved = False
            beta_, g_, val = self.state(m, claim, beta)
            idx = np.where(m > 0)[0]
            for j in idx[np.argsort(val[idx])]:
                m[j] -= 1
                if self.exact(m, claim, beta)[0] <= EPS:
                    improved = True
                    break
                m[j] += 1
        return m.sum(), m

    def verify(self, m, claim):
        """Independent check of a witness: integer, within capacity, claim false after exact refit
        from scratch (beta0 = 0)."""
        assert np.allclose(m, np.round(m)) and (self.usage(m) <= self.cap + 1e-9).all()
        s, N = self.sN_of(m)
        beta = bt.fit(self.d, s, N, self.lam, None)
        return claim.margin(beta, self.K)[0] <= EPS


# ------------------------------------------------------------ claim-level drivers
def topk_candidates(inst, A, k):
    """Competitor sets S (|S|=k): the claim 'A in top k' is false iff all of S are >= A for some S.
    Candidates: for r = 0..k, the r competitors with the smallest first-order cost of being put above
    A, plus the (k-r) highest-scoring other models. Heuristic family; on 6-model designs (k<=3) the
    family is exhaustive. Returns list of TopKClaim."""
    K = inst.d.K
    th = inst.beta0[:K]
    others = np.delete(np.arange(K), A)
    by_theta = others[np.argsort(-th[others])]
    cost = np.array([inst.first_order_k(PairClaim(A, j))[0] for j in others])
    by_cost = others[np.argsort(cost, kind="stable")]
    sets, seen = [], set()
    if K - 1 <= 7:  # exhaustive family
        import itertools
        cands = [np.array(c) for c in itertools.combinations(others, k)]
    elif k == 1:  # top-1: false iff some single j overtakes A; try the 8 cheapest and the 2 highest
        cands = [np.array([j]) for j in list(by_cost[:8]) + list(by_theta[:2])]
    else:
        cands = []
        for r in range(k + 1):
            S = list(by_cost[:r])
            for j in by_theta:
                if len(S) >= k:
                    break
                if j not in S:
                    S.append(j)
            cands.append(np.array(S))
    for S in cands:
        key = tuple(sorted(S))
        if key not in seen:
            seen.add(key)
            sets.append(TopKClaim(A, k, S))
    return sets


def solve_claim(inst, claim, relax=True, frac=0.25, rng=None):
    """Best verified witness for a claim. Returns dict with the sizes found by each solver and the
    best witness (upper bound on k*)."""
    import time
    out = {}
    if claim.kind == "topk":
        cl_list = topk_candidates(inst, claim.A, claim.k)
    else:
        cl_list = [claim]
    best = (np.inf, None, None)
    t = time.time()
    for cl in cl_list:
        kg, m = inst.greedy(cl, frac, return_m=True)
        if kg < best[0]:
            best = (kg, m, cl)
    out["greedy"] = best[0]
    out["t_greedy"] = time.time() - t
    cl = best[2] if best[2] is not None else cl_list[0]
    out["verified_greedy"] = bool(best[1] is not None and np.isfinite(best[0]) and (best[0] == 0 or inst.verify(np.round(best[1]), cl)))
    t = time.time()
    out["kfo"] = inst.first_order_k(cl)[0]
    out["oneshot"] = inst.one_shot(cl)[0]
    out["t_oneshot"] = time.time() - t
    out["relax"] = np.inf
    out["relax_cont"] = np.inf
    out["t_relax"] = np.nan
    out["verified_relax"] = False
    mbest = best[1]
    if relax and np.isfinite(best[0]) and best[0] > 0:
        t = time.time()
        Bc, kr, mr = inst.relax(cl, best[1])
        out["t_relax"] = time.time() - t  # incremental cost of the relaxation, given the greedy witness it starts from
        out["relax"], out["relax_cont"] = kr, Bc
        out["verified_relax"] = bool(mr is not None and np.isfinite(kr) and inst.verify(np.round(mr), cl))
        if mr is not None and kr < best[0]:
            mbest = mr
    if rng is not None:
        t = time.time()
        out["rand_med"], out["rand_min"] = inst.random_supporting(cl, rng)
        out["t_rand"] = time.time() - t
    k = min(out["greedy"], out["relax"])  # witnesses we hold (one-shot reported separately)
    out["k"] = k
    out["verified"] = bool(mbest is not None and np.isfinite(k) and (k == 0 or inst.verify(np.round(mbest), cl)))
    out["claim_used"] = cl
    out["m"] = mbest
    return out
