"""Worst-case changes of k comparisons that reverse a pair claim "i above j" (a^T beta > 0 -> <= 0).

Families: 'remove', 'flip_swap', 'flip_tie2win', 'flip_win2tie', 'flip_pooled' (one comparison = one unit of budget).
Every reported k is VERIFIED by an exact refit of the Bradley-Terry model on the modified data, so it is an
upper bound k* <= on the true minimum.  Three searches are reported:
  linear   : k_lin, smallest k whose first-order effects (influence ranking at the original fit) sum to >= gap
  oneshot  : smallest k such that applying the top-k of the original influence ranking reverses the claim (exact refit)
  greedy   : sequential batches: refit, re-rank influences at the current fit, take the next batch (exact refit each round)
"""
import numpy as np
from . import bt

FAMILIES = ["remove", "flip_swap", "flip_tie2win", "flip_win2tie", "flip_pooled"]
TARGETS = (0.0, 0.5, 1.0)


def move_gains(family, y, h):
    """Per-vote best first-order gain (reduction of the gap) and the new outcome for the move (nan for removal)."""
    n = len(y)
    best = np.full(n, -np.inf)
    ynew = np.full(n, np.nan)
    for t in TARGETS:
        if family == "flip_swap":
            ok = (y != 0.5) & (y == 1.0 - t) & (t != 0.5)
        elif family == "flip_tie2win":
            ok = (y == 0.5) & (t != 0.5)
        elif family == "flip_win2tie":
            ok = (y != 0.5) & (t == 0.5)
        elif family == "flip_pooled":
            ok = y != t
        else:
            raise ValueError(family)
        g = np.where(ok, (y - t) * h, -np.inf)
        upd = g > best
        best = np.where(upd, g, best)
        ynew = np.where(upd, t, ynew)
    return best, ynew


class Attacker:
    def __init__(self, V, beta_hat=None):
        self.V = V
        self.beta_hat = bt.fit(V) if beta_hat is None else beta_hat
        self.nfit = 0
        self.t = 0.0          # claim reversed when a^T beta <= t (t=0: pair order; t=-c: published-rank margin)
        self.last = None      # (y, w) of the last successful greedy attack

    # ----- state helpers -------------------------------------------------
    def _fit(self, y, w, beta0):
        self.nfit += 1
        return bt.fit(self.V, y=y, w=w, beta0=beta0)

    def _gains(self, family, a, y, w, beta, mod, unit="vote"):
        """gain per action (vote or cluster), new outcomes (flip), eligibility."""
        V = self.V
        _, H = bt.grad_hess(V, beta, y, w)
        u = np.linalg.solve(H, a)
        h = u[V.i] - u[V.j] + (u[V.P] * V.c if V.use_cov else 0.0)
        p = bt._sig(bt._eta(V, beta))
        if family == "remove":
            g = w * (y - p) * h
            g = np.where(w > 0, g, -np.inf)
            yn = None
        else:
            g, yn = move_gains(family, y, h)
            g = np.where((~mod) & (w > 0), g, -np.inf)
        return g, yn

    def _apply(self, family, y, w, mod, idx, yn):
        y, w, mod = y.copy(), w.copy(), mod.copy()
        if family == "remove":
            w[idx] = 0.0
        else:
            y[idx] = yn[idx]
        mod[idx] = True
        return y, w, mod

    # ----- searches --------------------------------------------------------
    def linear(self, a, family, unit="vote"):
        V = self.V
        y, w, mod = V.y, np.ones(V.N), np.zeros(V.N, bool)
        gap = float(a @ self.beta_hat) - self.t
        g, _ = self._gains(family, a, y, w, self.beta_hat, mod)
        if unit == "cluster":
            g = np.bincount(V.cluster, np.where(np.isfinite(g), g, 0.0))
        g = np.sort(g[np.isfinite(g) & (g > 0)])[::-1]
        cs = np.cumsum(g)
        if len(cs) == 0 or cs[-1] < gap:
            return None, gap
        return int(np.searchsorted(cs, gap) + 1), gap

    def oneshot(self, a, family, kmax, k_lin=None):
        V = self.V
        y0, w0, mod0 = V.y, np.ones(V.N), np.zeros(V.N, bool)
        g, yn = self._gains(family, a, y0, w0, self.beta_hat, mod0)
        order = np.argsort(-g)
        order = order[np.isfinite(g[order]) & (g[order] > 0)]
        kmax = min(kmax, len(order))
        beta0 = self.beta_hat

        def ok(k):
            y, w, _ = self._apply(family, y0, w0, mod0, order[:k], yn)
            b = self._fit(y, w, beta0)
            return float(a @ b) <= self.t

        return self._search(ok, kmax, k_lin)

    def _search(self, ok, kmax, k_lin):
        """smallest k in [1,kmax] with ok(k) (assumes monotone); None if not ok(kmax)."""
        if kmax < 1:
            return None
        k = max(1, min(kmax, int(round(k_lin)) if k_lin else 1))
        lo, hi = 0, None   # lo: known failure (0 trivially), hi: known success
        while True:
            if ok(k):
                hi = k
                break
            lo = k
            if k >= kmax:
                return None
            k = min(kmax, max(k + 1, int(k * 1.5)))
        while hi - lo > 1:
            m = (lo + hi) // 2
            if ok(m):
                hi = m
            else:
                lo = m
        return hi

    def greedy(self, a, family, kmax, frac=0.3, unit="vote"):
        """Sequential greedy with exact refit. Returns k (int or None) and the trajectory."""
        V = self.V
        y, w, mod = V.y.copy(), np.ones(V.N), np.zeros(V.N, bool)
        beta = self.beta_hat
        done_k = 0
        traj = []
        while True:
            gap = float(a @ beta) - self.t
            if gap <= 0:
                self.last = (y, w)
                return done_k, traj
            g, yn = self._gains(family, a, y, w, beta, mod)
            if unit == "cluster":
                gc = np.bincount(V.cluster, np.where(w > 0, g, 0.0), V.cluster.max() + 1)
                gc[~np.isfinite(gc)] = 0
                cand = np.argsort(-gc)
                cand = cand[gc[cand] > 0]
                gs = gc[cand]
            else:
                cand = np.argsort(-g)
                cand = cand[np.isfinite(g[cand]) & (g[cand] > 0)]
                gs = g[cand]
            if len(cand) == 0 or done_k >= kmax:
                return None, traj
            cs = np.cumsum(gs)
            k_rem = int(np.searchsorted(cs, gap) + 1) if cs[-1] >= gap else max(1, len(cand) // 10)
            b = max(1, int(frac * k_rem))
            b = min(b, len(cand), kmax - done_k)

            def trial(m):
                if unit == "cluster":
                    sel = np.isin(V.cluster, cand[:m])
                    yy, ww, mm = self._apply(family, y, w, mod, np.where(sel)[0], yn)
                else:
                    yy, ww, mm = self._apply(family, y, w, mod, cand[:m], yn)
                bb = self._fit(yy, ww, beta)
                return yy, ww, mm, bb

            yy, ww, mm, bb = trial(b)
            if float(a @ bb) <= self.t:     # reached inside this batch: smallest prefix (exact refit)
                lo, hi = 0, b
                while hi - lo > 1:
                    m = (lo + hi) // 2
                    if float(a @ trial(m)[3]) <= self.t:
                        hi = m
                    else:
                        lo = m
                fin = trial(hi)
                self.last = (fin[0], fin[1])
                traj.append((done_k + hi, float(a @ fin[3])))
                return done_k + hi, traj
            y, w, mod, beta = yy, ww, mm, bb
            done_k += b
            traj.append((done_k, float(a @ beta)))


_HINV = {}


def model_se(V, beta, a):
    """Model-based (inverse Fisher information) SE of a^T beta: sqrt(a^T H^-1 a); H^-1 cached per Votes object."""
    key = id(V)
    if key not in _HINV or _HINV[key][0] is not V:
        _, H = bt.grad_hess(V, beta, V.y, np.ones(V.N))
        _HINV[key] = (V, np.linalg.inv(H))
    af = np.zeros(V.P + 1); af[:len(a)] = a
    return float(np.sqrt(af @ _HINV[key][1] @ af))


def claim_stats(V, beta, i, j, unit_cluster=True):
    """Gap, SEs (vote / cluster sandwich), N_eff, psi for the claim theta_i - theta_j."""
    a = bt.pair_vec(V.P, i, j)
    psi, h, p, u = bt.psi(V, beta, a)
    gap = float(a @ beta)
    se_v = bt.sandwich_se(V, psi, cluster=False)
    se_c = bt.sandwich_se(V, psi, cluster=True)
    se_m = model_se(V, beta, a)
    n_ij = int(np.sum(((V.i == i) & (V.j == j)) | ((V.i == j) & (V.j == i))))
    n_touch = int(np.sum((V.i == i) | (V.j == i) | (V.i == j) | (V.j == j)))
    n_i = int(np.sum((V.i == i) | (V.j == i)))
    n_j = int(np.sum((V.i == j) | (V.j == j)))
    return dict(gap=gap, se_vote=se_v, se_cluster=se_c, z_vote=gap / se_v, z_cluster=gap / se_c,
                Neff_vote=4.0 / se_v ** 2, Neff_cluster=4.0 / se_c ** 2,
                se_model=se_m, Neff_model=4.0 / se_m ** 2, rho_vote=se_v / se_m, rho_cluster=se_c / se_m,
                n_ij=n_ij, n_touch=n_touch, n_i=n_i, n_j=n_j, N=V.N), a, psi
