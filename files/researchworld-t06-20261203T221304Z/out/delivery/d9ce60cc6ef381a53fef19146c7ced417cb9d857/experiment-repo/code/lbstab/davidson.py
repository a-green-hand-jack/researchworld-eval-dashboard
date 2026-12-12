"""Davidson tie model as an alternative leaderboard (robustness): P(i wins)=pi_i/D, P(tie)=nu sqrt(pi_i pi_j)/D, P(j wins)=pi_j/D,
D = pi_i + pi_j + nu sqrt(pi_i pi_j) with pi_i = exp(theta_i + gamma c) for the first player; params (theta_0..theta_{P-1}, gamma, log nu).
Ties are a third outcome here (y=.5), unlike the BT half-win loss. Removal/flip attacks: first-order ranking from per-vote scores,
sequential greedy with exact refits (same protocol as attacks.py)."""
import numpy as np, torch
from .bt import RIDGE

torch.set_default_dtype(torch.float64)


def _ll_vote(par, i, j, y, c, P, use_cov):
    ti = par[i] + (par[P] * c if use_cov else 0.0)
    tj = par[j]
    lnu = par[P + 1]
    lse = torch.logsumexp(torch.stack([ti, tj, lnu + 0.5 * (ti + tj)]), 0)
    win = ti - lse; lose = tj - lse; tie = lnu + 0.5 * (ti + tj) - lse
    return torch.where(y == 1.0, win, torch.where(y == 0.0, lose, tie))


class Dav:
    def __init__(self, V):
        self.V, self.P = V, V.P
        self.i = torch.as_tensor(V.i); self.j = torch.as_tensor(V.j); self.c = torch.as_tensor(V.c)
        self.K = V.P + 2

    def _ll(self, par, y, w):
        ll = _ll_vote(par, self.i, self.j, y, self.c, self.P, self.V.use_cov) if False else None
        ti = par[self.i] + (par[self.P] * self.c if self.V.use_cov else 0.0)
        tj = par[self.j]; lnu = par[self.P + 1]
        lse = torch.logsumexp(torch.stack([ti, tj, lnu + 0.5 * (ti + tj)]), 0)
        win = ti - lse; lose = tj - lse; tie = lnu + 0.5 * (ti + tj) - lse
        l = torch.where(y == 1.0, win, torch.where(y == 0.0, lose, tie))
        return (w * l).sum() - 0.5 * RIDGE * (par[:self.P] ** 2).sum() - 0.5 * 1e-8 * par[self.P:] .pow(2).sum()

    def fit(self, y=None, w=None, par0=None, maxit=40, tol=1e-9):
        y = torch.as_tensor(self.V.y if y is None else y); w = torch.ones(self.V.N) if w is None else torch.as_tensor(w, dtype=torch.float64)
        par = torch.zeros(self.K) if par0 is None else torch.as_tensor(par0).clone()
        f = lambda p: self._ll(p, y, w)
        cur = f(par)
        for _ in range(maxit):
            g = torch.autograd.functional.jacobian(f, par)
            H = -torch.autograd.functional.hessian(f, par)
            step = torch.linalg.solve(H + 1e-10 * torch.eye(self.K), g)
            t = 1.0
            while t > 1e-6:
                nxt = f(par + t * step)
                if nxt >= cur - 1e-12: break
                t *= 0.5
            par = par + t * step; cur = nxt
            if float((t * step).abs().max()) < tol: break
        return par.numpy()

    def scores(self, par, y):
        """per-vote score matrix (N x K) of the log-likelihood at par for outcomes y (analytic)."""
        V, P = self.V, self.P
        par = np.asarray(par); y = np.asarray(y, float)
        ti = par[V.i] + (par[P] * V.c if V.use_cov else 0.0); tj = par[V.j]; lnu = par[P + 1]
        eta = np.stack([ti, tj, lnu + 0.5 * (ti + tj)])
        p = np.exp(eta - eta.max(0)); p /= p.sum(0)
        w, l, t = (y == 1.0), (y == 0.0), (y == 0.5)
        dti = np.where(w, 1.0, np.where(t, 0.5, 0.0)) - (p[0] + 0.5 * p[2])
        dtj = np.where(l, 1.0, np.where(t, 0.5, 0.0)) - (p[1] + 0.5 * p[2])
        dnu = t.astype(float) - p[2]
        S = np.zeros((V.N, self.K)); r = np.arange(V.N)
        S[r, V.i] += dti; S[r, V.j] += dtj; S[:, P + 1] = dnu
        if V.use_cov: S[:, P] = dti * V.c
        return S

    def info(self, par, y, w):
        par = torch.as_tensor(par); y = torch.as_tensor(y); w = torch.as_tensor(w, dtype=torch.float64)
        return (-torch.autograd.functional.hessian(lambda p: self._ll(p, y, w), par)).numpy()


class DavAttacker:
    def __init__(self, V):
        self.V, self.D = V, Dav(V)
        self.par_hat = self.D.fit()
        self.nfit = 0

    def _gains(self, a, family, y, w, par, mod):
        V = self.V
        H = self.D.info(par, y, w)
        u = np.linalg.solve(H, a)
        S = {}
        # score under the three possible outcomes at the current fit
        for t in (0.0, 0.5, 1.0):
            S[t] = self.D.scores(par, np.full(V.N, t))
        eff = {t: S[t] @ u for t in S}                         # a^T H^-1 g_v(outcome t): effect of ADDING the vote with outcome t
        cur = np.where(y == 1.0, eff[1.0], np.where(y == 0.0, eff[0.0], eff[0.5]))
        if family == "remove":
            g = w * cur
            return np.where((w > 0), g, -np.inf), None
        best = np.full(V.N, -np.inf); yn = np.full(V.N, np.nan)
        for t in (0.0, 0.5, 1.0):
            gain = cur - eff[t]            # moving the outcome from y to t changes a^T beta by (eff[t]-cur) -> gain = cur-eff[t]
            gain = np.where(y != t, gain, -np.inf)
            upd = gain > best; best = np.where(upd, gain, best); yn = np.where(upd, t, yn)
        return np.where((~mod) & (w > 0), best, -np.inf), yn

    def greedy(self, a, family, kmax, frac=0.3):
        V = self.V
        y, w, mod = V.y.copy(), np.ones(V.N), np.zeros(V.N, bool)
        par = self.par_hat; done = 0
        while True:
            gap = float(a @ par[:len(a)])
            if gap <= 0: return done
            g, yn = self._gains(a, family, y, w, par, mod)
            cand = np.argsort(-g); cand = cand[np.isfinite(g[cand]) & (g[cand] > 0)]
            if len(cand) == 0 or done >= kmax: return None
            cs = np.cumsum(g[cand]); k_rem = int(np.searchsorted(cs, gap) + 1) if cs[-1] >= gap else max(1, len(cand) // 10)
            b = min(max(1, int(frac * k_rem)), len(cand), kmax - done)

            def trial(m):
                yy, ww, mm = y.copy(), w.copy(), mod.copy()
                if family == "remove": ww[cand[:m]] = 0
                else: yy[cand[:m]] = yn[cand[:m]]
                mm[cand[:m]] = True
                self.nfit += 1
                return yy, ww, mm, self.D.fit(yy, ww, par)
            yy, ww, mm, pp = trial(b)
            if float(a @ pp[:len(a)]) <= 0:
                lo, hi = 0, b
                while hi - lo > 1:
                    m = (lo + hi) // 2
                    if float(a @ trial(m)[3][:len(a)]) <= 0: hi = m
                    else: lo = m
                return done + hi
            y, w, mod, par = yy, ww, mm, pp
            done += b
