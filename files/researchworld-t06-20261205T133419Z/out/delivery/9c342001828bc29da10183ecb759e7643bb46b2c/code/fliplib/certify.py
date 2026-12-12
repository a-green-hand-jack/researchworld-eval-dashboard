"""Certified lower bound on the flip budget k* of a pair claim ('A above B'; or 'A in the top k' via a competitor set)
on a small design (MT-Bench: 6 models, 15 groups), by spatial branch and bound over theta.

The flipped state (theta, m) is the exact BT stationarity point of the perturbed counts, with move vector m >= 0
(remove: delete votes; flip: relabel votes) and theta_A <= theta_B.  Stationarity is
    scatter(s0 + sum m ds - (N0 + sum m dN) p(theta)) = lam * theta,
which is linear in m for fixed p.  Relaxation on a box of theta:  p_g in [sigma(eta_l), sigma(eta_u)] is tied to eta_g =
theta_a - theta_b by two lines (tangent at the interval midpoint, shifted by the exact sup deviation on the interval),
the products m_j p_g (remove moves, dN = -1) by their McCormick envelope, moves are continuous in [0, cap].  The LP
  min sum m   s.t. relaxed stationarity (residual tolerance TOL), caps, theta in box, theta_A <= theta_j (j in S)
is a lower bound on the integer budget of every state with theta in the box.  Boxes are split until the LP value exceeds
(incumbent - 1) (then no integer budget below the incumbent exists in the box) or the node limit is hit; the global bound
is then the smallest LP value among the open boxes.  The root box is a trust region that provably contains every
perturbed fit with at most T moves (strong convexity of the perturbed objective).
"""
import heapq
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from . import bt
from .bt import sigmoid

TOL = 1e-3   # residual tolerance on every stationarity equation (enlarges the feasible set: bound stays valid)


def trust_radii(inst, T):
    """Array rho[0..T]: every BT fit after <= t moves lies within l2 distance rho[t] of beta0 (inf once the argument fails).
    Induction over the moves taken one at a time in any order: after t moves the fit is within rho_t; one more move changes
    the objective's gradient at the current fit by at most g = max_j ||x_g|| |ds_j - p dN_j| (p over the interval implied by
    rho_t), and the objective is mu-strongly convex on 1-perp (every fit has sum theta = 0), with
    mu(rho, t) = lam + min_g lambda_2( sum_g N_g s'_g x x^T - t s'_g x_g x_g^T )  [remove; no t term for flip]
    where s'_g = sigma'(|eta0_g| + sqrt2 rho) bounds sigma' from below on the ball.  The step s solves s mu(rho_t+s, t+1) = g."""
    d = inst.d
    K = d.K
    eta0 = d.eta(inst.beta0)
    removes = bool(np.any(inst.mdN != 0))

    X = np.zeros((d.G, K))
    X[np.arange(d.G), d.ga] += 1.0
    X[np.arange(d.G), d.gb] -= 1.0
    XX = X[:, :, None] * X[:, None, :]

    def mu(rho, t):
        sp = bt.sigmoid(np.abs(eta0) + np.sqrt(2.0) * rho)
        sp = sp * (1 - sp)
        D = d.hessian(inst.N0 * sp, 0.0)[:K, :K]
        if removes:
            # after t removals N'_g = N_g - t_g, sum t_g <= t.  lambda_min on 1-perp is concave in (t_g), and
            # min_t min_u u'H(t)u = min_g lambda_min(D - t sp_g x_g x_g') (all removals in one group, caps ignored: conservative)
            Dg = D[None] - t * sp[:, None, None] * XX
            l2 = np.linalg.eigvalsh(Dg)[:, 1].min()
        else:
            l2 = np.linalg.eigvalsh(D)[1]
        return inst.lam + max(l2, 0.0)

    rho = 0.0
    out = [0.0]
    for t in range(int(T)):
        R = np.sqrt(2.0) * rho
        g = 0.0
        for j in range(inst.M):
            gi = inst.mg[j]
            plo, phi = bt.sigmoid(eta0[gi] - R), bt.sigmoid(eta0[gi] + R)
            c = max(abs(inst.mds[j] - plo * inst.mdN[j]), abs(inst.mds[j] - phi * inst.mdN[j]))
            g = max(g, np.sqrt(2.0) * c)
        step = None
        for s_ in np.geomspace(1e-5, 5.0, 400):
            if s_ * mu(rho + s_, t + 1) >= g * 1.001:
                step = s_
                break
        if step is None:
            break
        rho += step
        out.append(rho)
    return np.array(out + [np.inf] * (int(T) + 1 - len(out)))


def _line(a, b):
    """Midpoint tangent of sigma on [a,b]: returns slope, intercept, eps with |sigma(eta) - (c0 + c1 eta)| <= eps."""
    mid = 0.5 * (a + b)
    c1 = float(sigmoid(mid) * (1 - sigmoid(mid)))
    c0 = float(sigmoid(mid) - c1 * mid)
    g = np.linspace(a, b, 129)
    dev = np.abs(sigmoid(g) - c0 - c1 * g).max()
    return c1, c0, dev * 1.001 + 1e-9 + 0.1 * ((b - a) / 128) ** 2 / 8


class Certifier:
    def __init__(self, inst):
        assert not inst.d.use_home
        self.inst = inst
        d = inst.d
        self.K, self.G, self.M = d.K, d.G, inst.M
        self.rq = np.where(inst.mdN != 0)[0]          # moves with a product m_j p_g
        self.qpos = {int(j): t for t, j in enumerate(self.rq)}
        self.nv = self.K + self.G + self.M + len(self.rq)
        self.iT, self.iP, self.iM, self.iQ = 0, self.K, self.K + self.G, self.K + self.G + self.M

    def node_lp(self, lo, hi, S, A, Tbud):
        """LP value (inf if infeasible) over theta in [lo,hi]."""
        inst, d, K, G, M = self.inst, self.inst.d, self.K, self.G, self.M
        etal = lo[d.ga] - hi[d.gb]
        etau = hi[d.ga] - lo[d.gb]
        pl, pu = sigmoid(etal), sigmoid(etau)
        rows, cols, vals, rhs_u, rhs_l = [], [], [], [], []
        r = 0

        def add(entries, lb, ub):
            nonlocal r
            for c, v in entries:
                rows.append(r); cols.append(c); vals.append(v)
            rhs_l.append(lb); rhs_u.append(ub); r += 1

        # stationarity, node i: sum_g sgn_gi E_g - lam theta_i = 0
        ent = [dict() for _ in range(K)]
        const = np.zeros(K)
        for g in range(G):
            for i, sg in ((d.ga[g], 1.0), (d.gb[g], -1.0)):
                e = ent[i]
                e[self.iP + g] = e.get(self.iP + g, 0.0) - sg * inst.N0[g]
                const[i] += sg * inst.s0[g]
        for j in range(M):
            g = inst.mg[j]
            for i, sg in ((d.ga[g], 1.0), (d.gb[g], -1.0)):
                e = ent[i]
                e[self.iM + j] = e.get(self.iM + j, 0.0) + sg * inst.mds[j]
                if inst.mdN[j] != 0:
                    qj = self.iQ + self.qpos[j]
                    e[qj] = e.get(qj, 0.0) - sg * inst.mdN[j]
        for i in range(K):
            ent[i][self.iT + i] = ent[i].get(self.iT + i, 0.0) - inst.lam
            add(list(ent[i].items()), -const[i] - TOL, -const[i] + TOL)
        # sigmoid lines
        for g in range(G):
            c1, c0, eps = _line(etal[g], etau[g])
            # P - c1 (th_a - th_b) in [c0 - eps, c0 + eps]
            add([(self.iP + g, 1.0), (self.iT + d.ga[g], -c1), (self.iT + d.gb[g], c1)], c0 - eps, c0 + eps)
        # caps per source cell
        for c in range(3 * G):
            js = np.where(inst.msrc == c)[0]
            if len(js) > 1:
                add([(self.iM + int(j), 1.0) for j in js], -np.inf, inst.cap[c])
        # McCormick
        for t, j in enumerate(self.rq):
            g = inst.mg[j]
            cp = inst.cap[inst.msrc[j]]
            q, m, P = self.iQ + t, self.iM + int(j), self.iP + g
            add([(q, 1.0), (m, -pl[g])], 0.0, np.inf)
            add([(q, 1.0), (m, -pu[g])], -np.inf, 0.0)
            add([(q, 1.0), (P, -cp), (m, -pu[g])], -cp * pu[g], np.inf)
            add([(q, 1.0), (P, -cp), (m, -pl[g])], -np.inf, -cp * pl[g])
        # target: theta_A <= theta_j (all j in S)
        for j in S:
            add([(self.iT + A, 1.0), (self.iT + j, -1.0)], -np.inf, 0.0)
        add([(self.iT + i, 1.0) for i in range(K)], -TOL, TOL)   # ridge: sum theta = 0
        add([(self.iM + j, 1.0) for j in range(M)], -np.inf, Tbud)
        Am = coo_matrix((vals, (rows, cols)), shape=(r, self.nv)).tocsr()
        # row bounds -> A_ub, A_eq-free form
        rl, ru = np.array(rhs_l), np.array(rhs_u)
        fin_u, fin_l = np.isfinite(ru), np.isfinite(rl)
        from scipy.sparse import vstack
        Aub = vstack([Am[fin_u], -Am[fin_l]]).tocsr()
        bub = np.concatenate([ru[fin_u], -rl[fin_l]])
        bounds = [(lo[i], hi[i]) for i in range(K)] + [(pl[g], pu[g]) for g in range(G)] + \
                 [(0, inst.cap[inst.msrc[j]]) for j in range(M)] + \
                 [(0, inst.cap[inst.msrc[j]] * pu[inst.mg[j]]) for j in self.rq]
        c = np.zeros(self.nv)
        c[self.iM:self.iM + M] = 1.0
        res = linprog(c, A_ub=Aub, b_ub=bub, bounds=bounds, method="highs")
        if res.status == 2:
            return np.inf, None
        if res.status != 0:
            return -np.inf, None   # treated as 'cannot prune'
        return res.fun, res.x

    def certify(self, A, S, k_ub, node_limit=20000, time_limit=600.0, rho_cap=0.6, verbose=False):
        """Lower bound on the integer flip budget of 'theta_A <= theta_j for all j in S' (S = [B] for a pair claim).
        k_ub = verified witness size.  The budget searched is T = min(k_ub - 1, largest T whose trust radius is <= rho_cap):
        if every box is pruned, k* >= T + 1 (= k_ub when T = k_ub - 1: 'certified' optimal, else 'bound' with lb = T + 1).
        Returns dict(lb, status in {'certified','bound','open','no_trust_region'}, nodes, rho, T)."""
        import time
        t0 = time.time()
        inst = self.inst
        T = int(k_ub) - 1
        if T < 0:
            return dict(lb=0, status="certified", nodes=0, rho=0.0, T=0)
        rhos = trust_radii(inst, T)
        okT = np.where(rhos <= rho_cap)[0]
        T = int(okT.max())
        rho = float(rhos[T])
        if T == 0 and k_ub > 1:
            return dict(lb=1, status="no_trust_region", nodes=0, rho=rho, T=0)
        K = self.K
        lo = inst.beta0[:K] - rho
        hi = inst.beta0[:K] + rho
        val, _ = self.node_lp(lo, hi, S, A, T)
        nodes = 1
        heap, cnt = [], 0
        if np.isfinite(val) and val <= T + 1e-6:
            heapq.heappush(heap, (val, cnt, lo, hi))
        while heap:
            val, _, lo, hi = heapq.heappop(heap)
            if nodes >= node_limit or time.time() - t0 > time_limit:
                heapq.heappush(heap, (val, cnt, lo, hi))
                break
            w = hi - lo
            # split the widest side among theta coordinates
            i = int(np.argmax(w))
            mid = 0.5 * (lo[i] + hi[i])
            for a, b in ((lo[i], mid), (mid, hi[i])):
                l2, h2 = lo.copy(), hi.copy()
                l2[i], h2[i] = a, b
                v, _ = self.node_lp(l2, h2, S, A, T)
                nodes += 1
                if np.isfinite(v) and v <= T + 1e-6:
                    cnt += 1
                    heapq.heappush(heap, (v, cnt, l2, h2))
            if verbose and nodes % 200 < 2:
                print(f"  nodes {nodes} open {len(heap)} best {heap[0][0] if heap else None:.3f} width {w.max():.4f}", flush=True)
        if not heap:
            return dict(lb=T + 1, status="certified" if T + 1 == k_ub else "bound", nodes=nodes, rho=rho, T=T, seconds=time.time() - t0)
        lbv = heap[0][0]
        lb = int(np.ceil(lbv - 1e-6))
        return dict(lb=max(lb, 0), status="open", nodes=nodes, rho=rho, T=T, lp=lbv, open=len(heap), seconds=time.time() - t0)
