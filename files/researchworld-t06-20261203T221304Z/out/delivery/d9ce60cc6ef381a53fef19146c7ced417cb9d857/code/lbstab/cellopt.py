"""Best-attack search beyond greedy on small leaderboards (MT-Bench): votes with the same (i, j, outcome, position)
are exchangeable, so an attack is a vector of counts over cells. We (a) minimise the gap over the continuous
relaxation (weights; multi-start projected gradient, exact weighted refit) at a given budget k, and bisect on k; (b) round the
relaxed optimum and polish by integer swap moves; every reported integer attack is verified by an exact refit.
The relaxation optimum is a LOCAL-search result (the problem is non-convex): it is evidence on how loose greedy is,
not a lower-bound certificate."""
import numpy as np
from . import bt
from .bt import Votes


def build_cells(V):
    key = np.stack([V.i, V.j, (2 * V.y).astype(int), V.c.astype(int)], 1)
    u, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    Vc = Votes(u[:, 0], u[:, 1], u[:, 2] / 2.0, u[:, 3].astype(float), V.P, V.names, None, V.use_cov)
    return Vc, cnt.astype(float), u


def move_matrix(u, family):
    """columns = movable cells; returns (M [ncell x nmove], cap [nmove])."""
    ncell = len(u)
    idx = {tuple(r): n for n, r in enumerate(u)}
    cols, src = [], []
    for n, (i, j, y2, c) in enumerate(u):
        if family == "remove":
            col = np.zeros(ncell); col[n] = -1; cols.append(col); src.append(n)
        elif family == "flip_swap" and y2 in (0, 2):
            t = (i, j, 2 - y2, c)
            col = np.zeros(ncell); col[n] = -1
            if t in idx: col[idx[t]] += 1
            else: continue
            cols.append(col); src.append(n)
    return np.array(cols).T, np.array(src)


def proj_capped_simplex(x, cap, k):
    """Euclidean projection onto {0<=r<=cap, sum r = k}."""
    lo, hi = np.min(x - cap) - 1, np.max(x) + 1
    for _ in range(80):
        m = 0.5 * (lo + hi)
        s = np.clip(x - m, 0, cap).sum()
        if s > k: lo = m
        else: hi = m
    return np.clip(x - 0.5 * (lo + hi), 0, cap)


class CellProblem:
    def __init__(self, V, a, family, beta_hat):
        self.Vc, self.n, self.u = build_cells(V)
        self.M, self.src = move_matrix(self.u, family)
        self.cap = self.n[self.src]
        self.a, self.beta_hat = a, beta_hat
        self.family = family

    def gap_grad(self, r, beta0):
        W = self.n + self.M @ r
        b = bt.fit(self.Vc, w=W, beta0=beta0)
        _, H = bt.grad_hess(self.Vc, b, self.Vc.y, W)
        u = np.linalg.solve(H, self.a)
        h = u[self.Vc.i] - u[self.Vc.j] + (u[self.Vc.P] * self.Vc.c if self.Vc.use_cov else 0.0)
        p = bt._sig(bt._eta(self.Vc, b))
        psi = (self.Vc.y - p) * h                  # effect on a^T beta of ADDING one vote of the cell
        return float(self.a @ b), self.M.T @ psi, b

    def min_gap(self, k, starts, rng, iters=150, r_init=None):
        best, best_r = np.inf, None
        for s in range(starts):
            if r_init is not None and s == 0:
                r = proj_capped_simplex(r_init.copy(), self.cap, k)
            else:
                r = proj_capped_simplex(rng.random(len(self.cap)) * self.cap, self.cap, k)
            beta = self.beta_hat
            g, gr, beta = self.gap_grad(r, beta)
            eta = 1.0
            for _ in range(iters):
                improved = False
                for _ in range(12):
                    rn = proj_capped_simplex(r - eta * gr, self.cap, k)
                    gn, grn, bn = self.gap_grad(rn, beta)
                    if gn < g - 1e-12:
                        r, g, gr, beta, improved = rn, gn, grn, bn, True
                        eta *= 1.5
                        break
                    eta *= 0.4
                if not improved or g <= 0:
                    break
            if g < best:
                best, best_r = g, r.copy()
            if best <= 0:
                break
        return best, best_r

    def integer_gap(self, r_int):
        g, _, _ = self.gap_grad(r_int.astype(float), self.beta_hat)
        return g

    def round_polish(self, r, k, sweeps=30):
        """round to integers with sum k, then swap-polish (move one unit between cells while the gap decreases)."""
        r = np.minimum(np.floor(r + 1e-9), self.cap)
        rem = int(k - r.sum())
        frac_order = np.argsort(-(r - np.floor(r)))
        # distribute the remainder to cells with highest fractional part / spare capacity
        sp = np.where(r < self.cap)[0]
        for c in sp[np.argsort(-self.gap_grad(r, self.beta_hat)[1][sp])][:max(rem, 0)]:
            r[c] += 1
        g = self.integer_gap(r)
        for _ in range(sweeps):
            improved = False
            _, gr, _ = self.gap_grad(r, self.beta_hat)
            down = np.where(r > 0)[0]; up = np.where(r < self.cap)[0]
            # candidate swaps ordered by first-order improvement
            cand = sorted(((gr[u_] - gr[d_], d_, u_) for d_ in down for u_ in up if d_ != u_))[:12]
            for _, d_, u_ in cand:
                r2 = r.copy(); r2[d_] -= 1; r2[u_] += 1
                g2 = self.integer_gap(r2)
                if g2 < g - 1e-12:
                    r, g, improved = r2, g2, True
                    break
            if not improved or g <= 0:
                break
        return r, g


def best_attack(V, a, family, beta_hat, k_upper, seed=0, starts=8, iters=120):
    """Returns dict(k_relax: smallest real k with relaxed gap<=0 found, k_int: smallest integer k verified, ...)."""
    rng = np.random.default_rng(seed)
    P = CellProblem(V, a, family, beta_hat)
    # relaxed: bisection on real k
    lo, hi = 0.0, float(k_upper)
    g_hi, r_hi = P.min_gap(hi, starts, rng, iters)
    if g_hi > 0:
        return dict(k_relax=np.nan, k_int=np.nan, note="greedy bound infeasible in relaxation search")
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        g, r = P.min_gap(mid, starts, rng, iters, r_init=r_hi)
        if g <= 0: hi, r_hi = mid, r
        else: lo = mid
    k_relax = hi
    # integer: try k from floor(k_relax) upward, round + polish, exact verify
    k_int = np.nan
    for k in range(int(np.ceil(k_relax)), int(k_upper) + 1):
        g, r = P.min_gap(float(k), starts, rng, iters, r_init=r_hi)
        r_int, gi = P.round_polish(r, k)
        if gi <= 0:
            k_int = k
            break
    return dict(k_relax=k_relax, k_int=k_int, note="")
