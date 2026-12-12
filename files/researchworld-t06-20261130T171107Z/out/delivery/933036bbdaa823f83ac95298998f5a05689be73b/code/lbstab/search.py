"""Worst-case perturbation search for 'challenger c overtakes top item t' on a count-cell BT fit.

Arms: RM (remove votes), FL (change a vote's outcome), INS (insert votes involving the challenger).
k = number of votes touched.  The result is a feasible perturbation, hence an UPPER BOUND on the
true minimum, unless an exact solver confirms it.
"""
import math
import numpy as np
from scipy.special import expit
from . import bt

EPS = 1e-6  # a flip needs theta_c > theta_t + EPS (exact ties are not flips: they are decided by float noise)


class Ops:
    """Operation table.  Each op moves one vote: from outcome `frm` (or -1 = none) to outcome `to` (or -1 = none)
    in cell `cell`.  RM: (cell, y, -1); FL: (cell, y, y'); INS: (cell, -1, y)."""

    def __init__(self, d, counts0, arm, c=None, t=None):
        """Arms: RM, FL (any cell); RM_C, FL_C (only cells involving the challenger c, i.e. the item being promoted:
        the 'target-constrained' counterparts, as in rigging); INS (inserted votes in cells involving c only);
        INS_ANY (cells involving c or the top item t; diagnostic, not in the default arm set)."""
        C = counts0.shape[0]
        cell, frm, to = [], [], []
        if arm == "INS_ANY":
            inv = (np.abs(d.X[:, c]) > 0) | (np.abs(d.X[:, t]) > 0)
            cells = np.where(inv)[0]
        elif arm in ("INS", "RM_C", "FL_C"):
            cells = np.where(np.abs(d.X[:, c]) > 0)[0]
        else:
            cells = np.arange(C)
        L = len(cells)
        if arm in ("RM", "RM_C"):
            for k in range(3):
                cell += list(cells); frm += [k] * L; to += [-1] * L
        elif arm in ("FL", "FL_C"):
            for k in range(3):
                for k2 in range(3):
                    if k != k2:
                        cell += list(cells); frm += [k] * L; to += [k2] * L
        elif arm in ("INS", "INS_ANY"):
            for k in range(3):
                cell += list(cells); frm += [-1] * L; to += [k] * L
        else:
            raise ValueError(arm)
        self.cell = np.array(cell); self.frm = np.array(frm); self.to = np.array(to)
        self.arm = arm
        self.n = len(self.cell)
        yv = np.append(bt.YV, 0.0)  # index -1 -> 0 (unused)
        self.dS = np.where(self.to >= 0, bt.YV[np.maximum(self.to, 0)], 0.0) - np.where(self.frm >= 0, bt.YV[np.maximum(self.frm, 0)], 0.0)
        self.dN = (self.to >= 0).astype(float) - (self.frm >= 0).astype(float)
        self.origin_cap = np.where(self.frm >= 0, counts0[self.cell, np.maximum(self.frm, 0)], np.inf).astype(float)
        # groups sharing capacity: (cell, frm)
        self.group = np.where(self.frm >= 0, self.cell * 3 + self.frm, -1)

    def apply(self, counts, amounts):
        out = counts.copy()
        nz = np.nonzero(amounts)[0]
        for o in nz:
            a = amounts[o]
            if self.frm[o] >= 0:
                out[self.cell[o], self.frm[o]] -= a
            if self.to[o] >= 0:
                out[self.cell[o], self.to[o]] += a
        return out

    def capacity(self, amounts):
        """Remaining votes each op may still move (group capacity shared across ops with the same origin)."""
        used = np.zeros(3 * (self.cell.max() + 1) + 3)
        m = self.group >= 0
        np.add.at(used, self.group[m], amounts[m])
        cap = np.full(self.n, np.inf)
        cap[m] = self.origin_cap[m] - used[self.group[m]]
        return cap

    def gains(self, d, beta, H, v, X_a=None):
        """First-order reduction of Delta per moved vote."""
        u = np.linalg.solve(H, v)
        a = d.X @ u
        s = expit(d.X @ beta)
        return -a[self.cell] * (self.dS - self.dN * s[self.cell])


class Result:
    def __init__(self, k, amounts, beta, margin, nfits, solver):
        self.k, self.amounts, self.beta, self.margin, self.nfits, self.solver = k, amounts, beta, margin, nfits, solver


def _delta(d, counts, t, c, b0):
    beta, H = bt.fit(d, counts, b0)
    return beta[t] - beta[c], beta, H


def greedy(d, counts0, t, c, arm, max_k=None, ops=None, beta0=None):
    """Influence-guided greedy with exact refit and bisection back-off.  Returns Result or None."""
    ops = ops or Ops(d, counts0, arm, c, t)
    v = bt.contrast(d, t, c)
    nf = 0
    beta, H = bt.fit(d, counts0, beta0); nf += 1
    delta = beta[t] - beta[c]
    if delta <= 0:
        return Result(0, np.zeros(ops.n), beta, -delta, nf, "greedy")
    amounts = np.zeros(ops.n)
    seq = []  # unit-step order: list of (op, amount)
    total = 0
    cur = counts0
    max_k = max_k if max_k is not None else int(counts0.sum())
    for _ in range(400):
        g = ops.gains(d, beta, H, v)
        cap = ops.capacity(amounts)
        ok = (g > 1e-15) & (cap > 0)
        if not ok.any():
            return None
        idx = np.where(ok)[0]
        idx = idx[np.argsort(-g[idx])]
        est = delta / g[idx[0]]
        b = max(1, math.ceil(0.5 * est))
        b = min(b, max_k - total)
        if b <= 0:
            return None
        rem = b
        take = {}
        gcap = {}
        for o in idx:
            if rem <= 0:
                break
            grp = ops.group[o]
            avail = gcap.setdefault(grp, cap[o]) if grp >= 0 else cap[o]
            a = min(avail, rem)
            if a <= 0:
                continue
            take[o] = a
            rem -= a
            if grp >= 0:
                gcap[grp] = avail - a
        if not take:
            return None
        for o, a in take.items():
            amounts[o] += a
            seq.append((o, a))
        total += sum(take.values())
        cur = ops.apply(counts0, amounts)
        beta, H = bt.fit(d, cur, beta); nf += 1
        delta = beta[t] - beta[c]
        if delta < -EPS:
            break
    else:
        return None
    if delta >= -EPS:
        return None
    # unit expansion and bisection on prefix length
    units = []
    for o, a in seq:
        units += [o] * int(a)
    K = len(units)

    def prefix_amounts(L):
        am = np.zeros(ops.n)
        for o in units[:L]:
            am[o] += 1
        return am
    lo, hi = 0, K  # lo: not flipped (delta>0), hi: flipped
    hi_beta = beta
    b0 = beta
    while hi - lo > 1:
        mid = (lo + hi) // 2
        am = prefix_amounts(mid)
        dl, bb, _ = _delta(d, ops.apply(counts0, am), t, c, b0); nf += 1
        if dl < -EPS:
            hi, hi_beta = mid, bb
        else:
            lo = mid
    am = prefix_amounts(hi)
    return Result(hi, am, hi_beta, -(hi_beta[t] - hi_beta[c]), nf, "greedy")


def local_search(d, counts0, t, c, arm, res, ops=None, max_fits=1500, n_in=10, n_out=3):
    """Cell-swap local search: repeatedly drop one perturbed vote, then repair by moving perturbed votes
    to cells with larger first-order gain (exact refit accepts).  Never returns a larger k than `res`."""
    ops = ops or Ops(d, counts0, arm, c, t)
    v = bt.contrast(d, t, c)
    best = res
    am = res.amounts.copy()
    nf = 0
    beta = res.beta
    while nf < max_fits and am.sum() > 1:
        # drop the unit whose removal hurts least (exact)
        cands = np.nonzero(am)[0]
        trial = None
        for o in cands:
            am2 = am.copy(); am2[o] -= 1
            dl, bb, HH = _delta(d, ops.apply(counts0, am2), t, c, beta); nf += 1
            if trial is None or dl < trial[0]:
                trial = (dl, o, am2, bb, HH)
        dl, o, am2, bb, HH = trial
        improved = dl < -EPS
        it = 0
        while not improved and nf < max_fits and it < 30:
            it += 1
            cap = ops.capacity(am2)
            g = ops.gains(d, bb, HH, v)
            g = np.where(cap > 0, g, -np.inf)
            ins = np.argsort(-g)[:n_in]
            ins = [x for x in ins if np.isfinite(g[x]) and g[x] > 0]
            outs = np.nonzero(am2)[0]
            # prefilter predicted gain of move out->in = g[in]-g[out]
            moves = sorted(((g[i] - g[o2], o2, i) for o2 in outs for i in ins if i != o2), reverse=True)[:n_out * 2]
            bestm = None
            for pred, o2, i in moves:
                am3 = am2.copy(); am3[o2] -= 1; am3[i] += 1
                if ops.capacity(am3)[i] < 0:
                    continue
                dl3, bb3, HH3 = _delta(d, ops.apply(counts0, am3), t, c, bb); nf += 1
                if bestm is None or dl3 < bestm[0]:
                    bestm = (dl3, am3, bb3, HH3)
            if bestm is None or bestm[0] >= dl - 1e-12:
                break
            dl, am2, bb, HH = bestm
            improved = dl < -EPS
        if improved:
            am, beta = am2, bb
            best = Result(int(am.sum()), am.copy(), bb, -(bb[t] - bb[c]), nf, "ls")
        else:
            break
    return best


def predicted_k(d, counts0, t, c, arm, beta, H, ops=None):
    """First-order screening: Delta / (best per-vote gain).  Lower bound-like, used only to rank challengers."""
    ops = ops or Ops(d, counts0, arm, c, t)
    v = bt.contrast(d, t, c)
    g = ops.gains(d, beta, H, v)
    cap = ops.capacity(np.zeros(ops.n))
    g = np.where(cap > 0, g, -np.inf)
    gm = g.max()
    delta = beta[t] - beta[c]
    return delta / gm if gm > 0 else np.inf


def greedy_units(ds, t, c, max_steps=400, beta0=None):
    """Cluster-level removal: remove whole clusters (prompts / questions) one at a time, each time the cluster with
    the largest first-order gain at the current fit, exact refit after every step, until c overtakes t.
    Returns (number of clusters removed, number of votes in them) or None.  Upper bound (no local search)."""
    d = ds.design
    w = np.ones(ds.n)
    G = int(ds.cluster.max()) + 1
    v = bt.contrast(d, t, c)
    beta, H = bt.fit(d, ds.counts(w), beta0)
    if beta[t] - beta[c] <= 0:
        return 0, 0
    removed = []
    for _ in range(max_steps):
        u = np.linalg.solve(H, v)
        a = d.X @ u
        s = expit(d.X @ beta)
        gi = a[ds.cell] * (bt.YV[ds.y] - s[ds.cell]) * w            # first-order drop of Delta per vote (removal)
        gc = np.bincount(ds.cluster, weights=gi, minlength=G)
        gc[[g for g in removed]] = -np.inf
        g = int(np.argmax(gc))
        if not gc[g] > 0:
            return None
        removed.append(g)
        w[ds.cluster == g] = 0.0
        beta, H = bt.fit(d, ds.counts(w), beta)
        if beta[t] - beta[c] < -EPS:
            return len(removed), int(np.isin(ds.cluster, removed).sum())
    return None
