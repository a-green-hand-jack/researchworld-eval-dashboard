"""Bradley-Terry in class space.

A *class* is (item i, item j, home flag); each holds counts (i wins, j wins, ties).  The BT
(logistic) MLE on votes equals the MLE on these counts, so every fit and every attack below is
exact for the vote-level model while costing O(#classes).  Parameters are in natural-logit
units (Elo = 400/ln10 * logit); `ELO` converts.  Ties count as half a win each way
(tie='half'), or are dropped (tie='drop').  A tiny ridge (LAM) fixes the gauge and keeps
items with a perfect record finite; it is the same for all analyses.
"""
import numpy as np
import scipy.sparse as sp
from scipy.special import expit

ELO = 400.0 / np.log(10.0)
LAM = 1e-4
EPS = 1e-7   # a conclusion is reversed only when Delta < -EPS (logit units): exact ties do not count

# action = (src column, dst column); column 0: i wins, 1: j wins, 2: tie.  src None = injection.
DELETE = {"del_i": (0, None), "del_j": (1, None), "del_t": (2, None)}
FLIP = {"flip_ij": (0, 1), "flip_ji": (1, 0)}
FLIP_TIE = {"i_to_t": (0, 2), "j_to_t": (1, 2), "t_to_i": (2, 0), "t_to_j": (2, 1)}
INJECT = {"add_i": (None, 0), "add_j": (None, 1)}
BUDGETS = {"delete": DELETE, "flip": FLIP, "flip+tie": {**FLIP, **FLIP_TIE}, "inject": INJECT}


class Problem:
    def __init__(self, I, J, C, d, HF=None, tie="half", names=None):
        self.I = np.asarray(I, int); self.J = np.asarray(J, int)
        C = np.asarray(C, float).copy()
        if tie == "drop":
            C[:, 2] = 0
        keep = C.sum(1) > 0
        self.I, self.J, self.C = self.I[keep], self.J[keep], C[keep]
        self.HF = None if HF is None else np.asarray(HF, float)[keep]
        self.d, self.tie, self.names = d, tie, names
        self.K = len(self.I)
        self.home = self.HF is not None
        self.D = d + (1 if self.home else 0)
        r = np.arange(self.K)
        rows = [r, r]; cols = [self.I, self.J]; vals = [np.ones(self.K), -np.ones(self.K)]
        if self.home:
            rows.append(r); cols.append(np.full(self.K, d)); vals.append(self.HF)
        self.X = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                               shape=(self.K, self.D))
        self.X = self.X.toarray(); self.XT = np.ascontiguousarray(self.X.T)
        self.ridge = np.r_[np.full(d, LAM), np.full(self.D - d, 1e-6)]   # home term: negligible ridge, avoids singularity on tiny instances
        self.N = self.C.sum().item()

    def with_counts(self, C):
        p = object.__new__(Problem); p.__dict__.update(self.__dict__); p.C = C
        return p

    # ---- fitting -------------------------------------------------------------------------
    def fit(self, C=None, beta=None, tol=1e-9, maxit=50):
        C = self.C if C is None else C
        N = C.sum(1); S = C[:, 0] + 0.5 * C[:, 2]
        b = np.zeros(self.D) if beta is None else beta.copy()
        for _ in range(maxit):
            eta = self.X @ b
            p = expit(eta)
            g = self.XT @ (S - N * p) - self.ridge * b
            H = (self.XT * (N * p * (1 - p))) @ self.X + np.diag(self.ridge)
            step = np.linalg.solve(H + 1e-12 * np.eye(self.D), g)
            b = b + step
            if np.abs(step).max() < tol:
                break
        return b

    def hessian(self, b, C=None):
        C = self.C if C is None else C
        N = C.sum(1)
        p = expit(self.X @ b)
        return (self.XT * (N * p * (1 - p))) @ self.X + np.diag(self.ridge), p

    def contrast(self, a, b):
        c = np.zeros(self.D); c[a] = 1; c[b] = -1
        return c

    def se_delta(self, beta, a, b):
        H, _ = self.hessian(beta)
        c = self.contrast(a, b)
        return float(np.sqrt(c @ np.linalg.solve(H, c)))

    def all_deltas(self, beta):
        """Delta, sigma for all item pairs (a<b) from one Hessian inverse."""
        H, _ = self.hessian(beta)
        Hi = np.linalg.inv(H)[: self.d, : self.d]
        th = beta[: self.d]
        iu = np.triu_indices(self.d, 1)
        delta = th[:, None] - th[None, :]
        v = np.diag(Hi)[:, None] + np.diag(Hi)[None, :] - 2 * Hi
        return iu, delta[iu], np.sqrt(v[iu])

    # ---- attacks -------------------------------------------------------------------------
    def effects(self, beta, a, b, acts, C):
        """First-order change of Delta=theta_a-theta_b per single action in each class: (K, A)."""
        H, p = self.hessian(beta, C)
        u = np.linalg.solve(H, self.contrast(a, b))
        q = self.X @ u
        E = np.empty((self.K, len(acts)))
        for n, (src, dst) in enumerate(acts):
            dc = np.zeros(3)
            if src is not None: dc[src] -= 1
            if dst is not None: dc[dst] += 1
            dS = dc[0] + 0.5 * dc[2]; dN = dc.sum()
            E[:, n] = q * (dS - dN * p)
        return E


def _avail(C, acts, allowed=None):
    A = np.empty((C.shape[0], len(acts)))
    for n, (src, dst) in enumerate(acts):
        A[:, n] = np.inf if src is None else C[:, src]
    if allowed is not None:
        A[~allowed] = 0
    return A


def _apply(C, k, act, m):
    src, dst = act
    if src is not None: C[k, src] -= m
    if dst is not None: C[k, dst] += m


def attack_greedy(P, beta0, a, b, budget="delete", rule=1, cap=None, cost=None, maxsteps=100000, allowed=None):
    """Greedy influence attack with exact refit.  Orient so Delta_ab>0 at beta0.

    rule: int m  -> refit every m votes (m=1: refit after every vote);
          float f in (0,1) -> batch = ceil(f * first-order votes still needed).
    Returns dict(k, plan, steps, delta0, ok); k is the verified number of votes (cost-weighted
    if cost is given), None when the budget cannot flip it.
    """
    names = list(BUDGETS[budget]); acts = [BUDGETS[budget][n] for n in names]
    costs = np.ones(len(acts)) if cost is None else np.array([cost.get(n, 1.0) for n in names])
    C = P.C.copy()
    beta = beta0.copy()
    delta0 = beta[a] - beta[b]
    assert delta0 > 0
    cap = cap if cap is not None else 10 * P.N
    plan = {}; used = 0.0; steps = 0
    while True:
        delta = beta[a] - beta[b]
        if delta < -EPS:
            return dict(k=used, plan=plan, steps=steps, delta0=delta0, ok=True)
        if used >= cap or steps >= maxsteps:
            return dict(k=None, plan=plan, steps=steps, delta0=delta0, ok=False)
        E = P.effects(beta, a, b, acts, C) / costs
        A = _avail(C, acts, allowed)
        E = np.where(A > 0, E, np.inf)
        idx = np.unravel_index(np.argmin(E), E.shape)
        best = E[idx]
        if not np.isfinite(best) or best >= 0:
            return dict(k=None, plan=plan, steps=steps, delta0=delta0, ok=False)
        k, n = idx
        if isinstance(rule, float):
            m = int(np.ceil(rule * delta / -best))
        else:
            m = int(rule)
        m = int(max(1, min(m, A[k, n], cap - used)))
        # try m; if overshooting, shrink the batch by bisection (monotone in m)
        C2 = C.copy(); _apply(C2, k, acts[n], m)
        b2 = P.fit(C2, beta)
        if b2[a] - b2[b] < -EPS and m > 1:
            lo, hi = 0, m   # hi flips, lo does not
            while hi - lo > 1:
                mid = (lo + hi) // 2
                C3 = C.copy(); _apply(C3, k, acts[n], mid)
                b3 = P.fit(C3, beta)
                if b3[a] - b3[b] < -EPS: hi = mid
                else: lo = mid
            m = hi; C2 = C.copy(); _apply(C2, k, acts[n], m); b2 = P.fit(C2, beta)
        C, beta = C2, b2
        plan[(int(k), names[n])] = plan.get((int(k), names[n]), 0) + m
        used += m * costs[n]; steps += 1


def verify(P, beta0, a, b, plan, budget="delete"):
    """Refit from scratch under a plan {(class, action): count}; returns Delta after attack."""
    acts = BUDGETS[budget]
    C = P.C.copy()
    for (k, nm), m in plan.items():
        _apply(C, k, acts[nm], m)
    if (C < -1e-9).any():
        return None
    beta = P.fit(C)
    return beta[a] - beta[b]


def attack_newton1(P, beta0, a, b, budget="delete", cap=None, allowed=None):
    """One-step Newton ordering: rank (class, action) by first-order effect once at the MLE,
    take them in that order up to class counts, bisect on the number of votes with exact refit."""
    names = list(BUDGETS[budget]); acts = [BUDGETS[budget][n] for n in names]
    E = P.effects(beta0, a, b, acts, P.C)
    A = _avail(P.C, acts, allowed)
    cap = cap if cap is not None else 10 * P.N
    order = np.dstack(np.unravel_index(np.argsort(E, axis=None), E.shape))[0]
    seq = []; tot = 0
    for k, n in order:
        if E[k, n] >= 0: break
        m = min(A[k, n], cap - tot)
        if m <= 0: continue
        seq.append((int(k), n, m)); tot += m
        if tot >= cap: break

    def build(kk):
        C = P.C.copy(); plan = {}; left = kk
        for k, n, m in seq:
            t = int(min(m, left))
            if t <= 0: break
            _apply(C, k, acts[n], t); plan[(k, names[n])] = t; left -= t
        return C, plan
    C, plan = build(tot)
    bb = P.fit(C, beta0)
    if not (bb[a] - bb[b] < -EPS):
        return dict(k=None, plan=plan, steps=1, ok=False)
    lo, hi = 0, int(tot)
    steps = 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        C, pl = build(mid); steps += 1
        bm = P.fit(C, beta0)
        if bm[a] - bm[b] < -EPS: hi = mid
        else: lo = mid
    C, plan = build(hi)
    return dict(k=float(hi), plan=plan, steps=steps, ok=True)


def amip_k(P, beta0, a, b, budget="delete", allowed=None):
    """First-order (AMIP-style) estimate: smallest k whose summed first-order effects reach
    -Delta_hat, classes limited by their counts.  An estimate, not a bound."""
    names = list(BUDGETS[budget]); acts = [BUDGETS[budget][n] for n in names]
    E = P.effects(beta0, a, b, acts, P.C); A = _avail(P.C, acts, allowed)
    delta = beta0[a] - beta0[b]
    flat = np.argsort(E, axis=None)
    tot = 0.0; k = 0.0
    for f in flat:
        kk, n = np.unravel_index(f, E.shape)
        e = E[kk, n]
        if e >= 0: break
        m = min(A[kk, n], 10 * P.N)
        need = (delta - tot) / -e
        if need <= m:
            return k + need
        tot += m * -e; k += m
    return np.inf


def prune(P, beta0, a, b, plan, budget="delete", rounds=3):
    """Drop votes from a verified plan while it still flips; returns a (weakly) smaller plan."""
    plan = dict(plan)
    for _ in range(rounds):
        changed = False
        for key in sorted(plan, key=lambda x: plan[x]):
            lo, hi = 0, plan[key]       # hi keeps it flipped; find smallest count that still flips
            while hi - lo > 1:
                mid = (lo + hi) // 2
                t = dict(plan); t[key] = mid
                dl = verify(P, beta0, a, b, t, budget)
                if dl is not None and dl < -EPS: hi = mid
                else: lo = mid
            if hi > 0:
                t = dict(plan); t[key] = 0
                dl = verify(P, beta0, a, b, t, budget)
                if dl is not None and dl < -EPS: hi = 0
            if hi != plan[key]:
                plan[key] = hi; changed = True
        plan = {k: v for k, v in plan.items() if v > 0}
        if not changed: break
    return plan


def cost_of(plan, cost=None):
    return sum(v * (1.0 if cost is None else cost.get(k[1], 1.0)) for k, v in plan.items())


def refine_swap(P, beta0, a, b, plan, budget="delete", rounds=25, ntry=6, cost=None, allowed=None):
    """Try to find a smaller verified plan: drop one unit, then hill-climb Delta by single-unit
    swaps (restore one deleted/flipped vote, apply a different one), screened to first order and
    each trial refit exactly.  Returns the best verified plan found (never larger than `plan`)."""
    names = list(BUDGETS[budget]); acts = [BUDGETS[budget][n] for n in names]
    nidx = {n: i for i, n in enumerate(names)}
    unit = np.array([1.0 if cost is None else cost.get(n, 1.0) for n in names])
    best = dict(plan)
    while True:
        base = {k: v for k, v in best.items() if v > 0}
        if sum(base.values()) <= 1:
            return best
        # drop the unit whose removal hurts least (smallest Delta after refit)
        cands = []
        for key in base:
            t = dict(base); t[key] -= 1
            dl = verify(P, beta0, a, b, t, budget)
            if dl is not None: cands.append((dl, key))
        cands.sort(key=lambda x: x[0])
        cur = dict(base); cur[cands[0][1]] -= 1
        found = False
        for _ in range(rounds):
            Cc = P.C.copy()
            for (k, nm), m in cur.items(): _apply(Cc, k, acts[nidx[nm]], m)
            beta = P.fit(Cc, beta0)
            if beta[a] - beta[b] < -EPS:
                found = True; break
            E = P.effects(beta, a, b, acts, Cc) / unit
            A = _avail(Cc, acts, allowed)
            Ev = np.where(A > 0, E, np.inf)
            flatv = np.argsort(Ev, axis=None)[:30]
            vs = [np.unravel_index(f, Ev.shape) for f in flatv if np.isfinite(Ev.flat[f]) and Ev.flat[f] < 0]
            swaps = []
            for (k, nm), m in cur.items():
                if m <= 0: continue
                eu = E[k, nidx[nm]]           # effect of (re)applying u; restoring it undoes this
                for (kv, nv) in vs:
                    if (kv, names[nv]) == (k, nm): continue
                    if unit[nv] != unit[nidx[nm]]: continue
                    swaps.append((Ev[kv, nv] - eu, (k, nm), (int(kv), names[nv])))
            swaps.sort(key=lambda x: x[0])
            trial_best = None
            for sc, u, vv in swaps[:ntry]:
                t = dict(cur); t[u] -= 1; t[vv] = t.get(vv, 0) + 1
                dl = verify(P, beta0, a, b, t, budget)
                if dl is not None and (trial_best is None or dl < trial_best[0]): trial_best = (dl, t)
            if trial_best is None or trial_best[0] >= beta[a] - beta[b] - 1e-12:
                break
            cur = trial_best[1]
            if trial_best[0] < -EPS:
                found = True; break
        if found:
            best = {k: v for k, v in cur.items() if v > 0}
            best = prune(P, beta0, a, b, best, budget)
        else:
            return best


def fw_min_delta(P, beta0, a, b, T, acts, names, r0=None, iters=40, allowed=None, tol=1e-10):
    """Frank-Wolfe on the continuous relaxation: minimise Delta(r) over r>=0, r<=avail, sum r = T
    (r = per class-action amounts, fractional counts allowed in the fit).  Returns (Delta, r)."""
    K, A = P.K, len(acts)
    avail = _avail(P.C, acts, allowed).copy()
    avail = np.minimum(avail, T)
    r = np.zeros((K, A)) if r0 is None else r0.copy()
    if r0 is None:
        r[np.unravel_index(0, r.shape)] = 0
    def apply(r):
        C = P.C.copy()
        for n, (src, dst) in enumerate(acts):
            if src is not None: C[:, src] -= r[:, n]
            if dst is not None: C[:, dst] += r[:, n]
        return C
    beta = beta0.copy(); C = apply(r); beta = P.fit(C, beta)
    for it in range(iters):
        G = P.effects(beta, a, b, acts, C)
        G = np.where(avail > 0, G, np.inf)
        order = np.argsort(G, axis=None)
        s = np.zeros_like(r); left = T
        for f in order:
            k, n = np.unravel_index(f, G.shape)
            if not np.isfinite(G[k, n]): break
            t = min(avail[k, n], left)
            s[k, n] = t; left -= t
            if left <= 1e-12: break
        if r.sum() == 0:
            r = s; C = apply(r); beta = P.fit(C, beta); continue
        # line search on lambda in {1, 1/2, 1/4, ...} (exact refit)
        cur = beta[a] - beta[b]; best = None
        for lam in [1.0, 0.5, 0.25, 0.125, 0.0625]:
            r2 = r + lam * (s - r); C2 = apply(r2)
            if (C2 < -1e-9).any(): continue
            b2 = P.fit(C2, beta)
            d2 = b2[a] - b2[b]
            if d2 < cur - tol and (best is None or d2 < best[0]): best = (d2, r2, C2, b2)
            if best is not None: break
        if best is None: break
        _, r, C, beta = best
    return beta[a] - beta[b], r


def attack_fw(P, beta0, a, b, budget="delete", start_plan=None, allowed=None, iters=40, bis=12):
    """Continuous-relaxation refinement: from a verified plan, bisect the smallest budget T at which
    Frank-Wolfe (started at the plan rescaled to T) still reaches Delta<0, then round up + prune.
    Returns dict like the other attacks; never worse than start_plan (verified)."""
    names = list(BUDGETS[budget]); acts = [BUDGETS[budget][n] for n in names]
    nidx = {n: i for i, n in enumerate(names)}
    r_start = np.zeros((P.K, len(acts)))
    for (k, nm), m in start_plan.items(): r_start[k, nidx[nm]] = m
    hi = r_start.sum(); r_hi = r_start; lo = 0.0
    best_plan = dict(start_plan)
    for _ in range(bis):
        mid = 0.5 * (lo + hi)
        d, r = fw_min_delta(P, beta0, a, b, mid, acts, names, r0=r_hi * (mid / hi), iters=iters, allowed=allowed)
        if d < -EPS: hi, r_hi = mid, r
        else: lo = mid
    plan = {}
    rr = np.ceil(r_hi - 1e-9)
    for k in range(P.K):
        for n in range(len(acts)):
            if rr[k, n] > 0: plan[(k, names[n])] = int(rr[k, n])
    dl = verify(P, beta0, a, b, plan, budget)
    if dl is not None and dl < -EPS:
        plan = prune(P, beta0, a, b, plan, budget)
        if cost_of(plan) < cost_of(best_plan): best_plan = plan
    return dict(k=cost_of(best_plan), plan=best_plan, ok=True)
