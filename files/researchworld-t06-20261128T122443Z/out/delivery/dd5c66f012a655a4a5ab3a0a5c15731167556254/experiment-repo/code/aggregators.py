"""Alternative aggregators on the same class-count boards (Q5, tier 2): Davidson tie model and win rate.
Each exposes: fit(n), score(n) (item scores whose order is the ranking), classwise first-order reductions of Delta = s_a - s_b for
removing / flipping one vote of each class, and a greedy search whose witness is verified by a from-scratch refit (upper bound only)."""
import numpy as np, torch
from torch.func import jacrev, hessian
import bt

torch.set_default_dtype(torch.float64)
LAM = bt.LAM


class Davidson:
    """P(i wins)=e^{th_i}/Z, P(tie)=nu e^{(th_i+th_j)/2}/Z, P(j wins)=e^{th_j}/Z; parameters (theta, log nu); ridge LAM on theta."""
    name = "davidson"

    def __init__(self, bd):
        self.bd = bd
        self.M = bd.M
        di = bd.D[:, :bd.M]
        self.I = torch.tensor(np.argmax(di, 1)); self.J = torch.tensor(np.argmin(di, 1))
        self.P = bd.P

    def logp(self, phi):
        th, ln = phi[:self.M], phi[self.M]
        ti, tj = th[self.I], th[self.J]
        s = ln + 0.5 * (ti + tj)
        lz = torch.logsumexp(torch.stack([ti, tj, s], 1), 1)
        return torch.stack([tj - lz, s - lz, ti - lz], 1).reshape(-1)

    def loss(self, phi, n):
        return -(n * self.logp(phi)).sum() + 0.5 * LAM * (phi[:self.M] ** 2).sum()

    def fit(self, n, phi0=None, tol=1e-9):
        n = torch.as_tensor(n)
        phi = torch.zeros(self.M + 1) if phi0 is None else torch.as_tensor(phi0).clone()
        f = lambda p: self.loss(p, n)
        L = f(phi)
        for _ in range(100):
            g = torch.autograd.functional.jacobian(f, phi)
            if g.abs().max() < tol:
                break
            H = hessian(f)(phi) + 1e-12 * torch.eye(self.M + 1)
            step = torch.linalg.solve(H, g)
            t = 1.0
            while True:
                p2 = phi - t * step
                L2 = f(p2)
                if L2 <= L + 1e-12 or t < 1e-8:
                    break
                t *= 0.5
            phi, L = p2, L2
        return phi.numpy()

    def score(self, phi):
        return phi[:self.M]

    def class_grads(self, phi):
        """(3P, K) gradients of the class log-probabilities and the Hessian of the loss at the optimum for counts n (caller supplies n)."""
        return jacrev(self.logp)(torch.as_tensor(phi)).numpy()

    def hess(self, phi, n):
        return hessian(lambda p: self.loss(p, torch.as_tensor(n)))(torch.as_tensor(phi)).numpy()


def class_partner(c):
    return c + 2 if c % 3 == 0 else c - 2


def reductions(agg, phi, n, a, b):
    """First-order reduction of Delta = th_a - th_b when ONE vote of class c is removed (rem) or flipped to the opposite decisive class (flip).
    Positive lowers Delta.  Removing a vote of class c changes the gradient of the loss by -grad logp_c, so dphi = -H^-1 grad logp_c."""
    J = agg.class_grads(phi)
    H = agg.hess(phi, n)
    cvec = np.zeros(len(phi)); cvec[a], cvec[b] = 1, -1
    u = np.linalg.solve(H, cvec)
    r_rem = J @ u                                       # c^T H^-1 grad logp_c : reduction of Delta by removing one vote
    r_flip = np.full(len(n), -np.inf)
    for c in range(len(n)):
        if c % 3 != 1:
            r_flip[c] = r_rem[c] - r_rem[class_partner(c)]
    return r_rem, r_flip


def greedy_davidson(agg, bd, n0, a, b, mode, max_votes=None):
    """Greedy: take the class with the largest first-order reduction, refit exactly, repeat until Delta < 0.  Witness verified from scratch."""
    n = n0.copy()
    phi = agg.fit(n)
    x = np.zeros_like(n)
    k = 0
    max_votes = int(n0.sum()) if max_votes is None else max_votes
    while phi[a] - phi[b] >= 0:
        if k >= max_votes:
            return dict(k=np.inf, ok=False)
        r_rem, r_flip = reductions(agg, phi, n, a, b)
        r = r_rem if mode == "remove" else r_flip
        score = np.where((n > 0) & (r > 0), r, -np.inf)
        if not np.isfinite(score).any():
            return dict(k=np.inf, ok=False)
        c = int(np.argmax(score))
        n[c] -= 1; x[c] += 1
        if mode == "flip":
            n[class_partner(c)] += 1
        k += 1
        phi = agg.fit(n, phi)
    phi_f = agg.fit(n)                                  # from scratch
    ok = bool(phi_f[a] - phi_f[b] < 0)
    return dict(k=float(k) if ok else np.inf, ok=ok, x=x)


class WinRate:
    """Item score = (wins + half ties) / games over all the item's votes.  Exact one-vote effects (non-linear in counts through the denominators)."""
    name = "winrate"

    def __init__(self, bd):
        self.bd = bd
        di = bd.D[:, :bd.M]
        self.I = np.argmax(di, 1); self.J = np.argmin(di, 1); self.M = bd.M; self.P = bd.P

    def stats(self, n):
        n3 = n.reshape(self.P, 3)
        w_i = n3[:, 2] + 0.5 * n3[:, 1]; w_j = n3[:, 0] + 0.5 * n3[:, 1]
        g = n3.sum(1)
        W = np.bincount(self.I, w_i, self.M) + np.bincount(self.J, w_j, self.M)
        G = np.bincount(self.I, g, self.M) + np.bincount(self.J, g, self.M)
        return W, G

    def score(self, n):
        W, G = self.stats(n)
        return W / np.maximum(G, 1)

    def greedy(self, n0, a, b, mode):
        """Greedy on the exact gap: only votes involving a or b change s_a - s_b.  Candidate classes of pairs touching a or b; pick the best exact new gap."""
        n = n0.copy()
        x = np.zeros_like(n)
        k = 0
        cand = [c for c in range(len(n)) if self.I[c // 3] in (a, b) or self.J[c // 3] in (a, b)]
        cand = np.array(cand)
        while True:
            W, G = self.stats(n)
            s = W / np.maximum(G, 1)
            if s[a] - s[b] < 0:
                break
            best, bgap = None, np.inf
            pI, pJ, oc = self.I[cand // 3], self.J[cand // 3], cand % 3
            for idx, c in enumerate(cand):
                if n[c] <= 0 or (mode == "flip" and oc[idx] == 1):
                    continue
                yi = [0.0, 0.5, 1.0][oc[idx]]                            # outcome for the first item of the pair
                dW_i, dW_j, dG = -yi, -(1 - yi), -1.0
                if mode == "flip":
                    dW_i, dW_j, dG = (1 - 2 * yi), -(1 - 2 * yi), 0.0
                Wn, Gn = W.copy(), G.copy()
                Wn[pI[idx]] += dW_i; Wn[pJ[idx]] += dW_j
                if mode == "remove":
                    Gn[pI[idx]] += dG; Gn[pJ[idx]] += dG
                sn = Wn / np.maximum(Gn, 1)
                gap = sn[a] - sn[b]
                if gap < bgap:
                    best, bgap = c, gap
            if best is None:
                return dict(k=np.inf, ok=False)
            n[best] -= 1; x[best] += 1
            if mode == "flip":
                n[class_partner(best)] += 1
            k += 1
            if k > n0.sum():
                return dict(k=np.inf, ok=False)
        return dict(k=float(k), ok=True, x=x)

    def first_order_r(self, n, a, b, mode):
        """Per-class exact reduction of Delta from one vote of the class (one-vote effect at the full-sample counts) -- used for N_eff / first-order budget."""
        W, G = self.stats(n)
        s = W / np.maximum(G, 1)
        r = np.zeros(len(n))
        for c in range(len(n)):
            p = c // 3
            i, j, oc = self.I[p], self.J[p], c % 3
            if not ({i, j} & {a, b}):
                continue
            yi = [0.0, 0.5, 1.0][oc]
            if mode == "remove":
                dWi, dWj, dGi = -yi, -(1 - yi), -1.0
            else:
                if oc == 1:
                    r[c] = -np.inf; continue
                dWi, dWj, dGi = 1 - 2 * yi, -(1 - 2 * yi), 0.0
            gap0 = s[a] - s[b]
            Wn, Gn = W.copy(), G.copy()
            Wn[i] += dWi; Wn[j] += dWj
            Gn[i] += dGi; Gn[j] += dGi
            sn = Wn / np.maximum(Gn, 1)
            r[c] = gap0 - (sn[a] - sn[b])
        return r
