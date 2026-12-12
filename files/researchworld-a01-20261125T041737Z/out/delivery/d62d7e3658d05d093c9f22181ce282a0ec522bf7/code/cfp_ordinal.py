"""Exact CFP for two more rank-based rules, static rivals, weak first (target >= every rival on the aggregate), infimum of strict first.
S is M x n (higher better), t the target, c_j cost per point, h_j the uplift cap. Return (cost, delta, info); cost = inf if infeasible, or
(inf, None, info with optimal=False) when the ILP stopped without an incumbent (unsolved, not infeasible).

plurality: score_x = sum_j share_xj, share = 1/(# models at the top of task j) for the models at the top, 0 otherwise. The target is evaluated against the
rivals only: it holds task j iff its uplifted score >= the best rival score on j (infimum of strictly above; a tie is an epsilon move), and then the rival(s)
at the top of j lose their share. Small covering ILP over x_j in {0,1}, cost c_j * max(0, top_j - S_tj), x_j = 1 forced where the cost is 0.

copeland: score_x = sum_{y != x} [1 if x beats y, 1/2 if they tie] where x beats y when it is strictly better on more tasks than y (task ties count for neither).
Uplift moves the target's pairwise margin m_r = #wins - #losses against rival r; passing a strictly higher rival on a task is worth +2 to m_r, an equal one +1 (cost 0).
The rival-rival pairs are fixed, so C_r = C_r^{-t} + (1 - b_r), with b_r the target's pairwise result against r. ILP over the Borda-style nested pass variables y[j,l].
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix

INF = float("inf")
EPS = 1e-12


def plurality_shares(S):
    """M x n share matrix among the rows of S (1/#ties for the top models of each task)."""
    top = S.max(0)
    win = S >= top - EPS
    return win / win.sum(0, keepdims=True)


def plurality_cfp(S, t, c, h, time_limit=60):
    M, n = S.shape
    rv = np.array([r for r in range(M) if r != t])
    R = S[rv]
    sh = plurality_shares(R)                       # shares among rivals only
    top = R.max(0)
    d_need = np.maximum(top - S[t], 0.0)
    free = d_need <= EPS
    avail = free | (d_need <= h + EPS)
    W = sh.sum(1)                                  # rival plurality scores before the target takes anything
    # t holds the tasks x; rival r keeps W_r - sum_j sh_rj x_j; need  sum_j x_j >= that for every rival
    if not avail.any() and W.max() > 0: return INF, None, dict(optimal=True, nvars=0)
    lo_x = free.astype(float); hi_x = avail.astype(float)
    # constraint rows: sum_j (1 + sh_rj) x_j >= W_r
    A = (1.0 + sh).astype(float)
    keep = W > 0
    if not keep.any(): return 0.0, np.zeros(n), dict(optimal=True, nvars=0)
    cost = np.where(free, 0.0, c * d_need)
    res = milp(cost, constraints=LinearConstraint(A[keep], W[keep] - 1e-9, np.inf), integrality=np.ones(n),
               bounds=Bounds(lo_x, hi_x), options=dict(time_limit=time_limit))
    if res.x is None: return INF, None, dict(optimal=(res.status == 2), status=res.status)
    x = np.round(res.x) > 0.5
    d = np.where(x & ~free, d_need, 0.0)
    return float(c @ d), d, dict(optimal=(res.status == 0), nvars=n, status=res.status)


def pair_outcome(S, t, rows=None):
    """m_r = #(S_t > S_r) - #(S_t < S_r) over tasks, for every row r (the target's own entry is 0)."""
    return np.sign(S[t][None, :] - S).sum(1)


def copeland_scores(S):
    """Copeland scores of all rows, computed in row blocks (M x M pair matrix would be too large for the OLL field)."""
    M, n = S.shape
    C = np.zeros(M)
    for a in range(0, M, 512):
        blk = S[a:a + 512]
        m = np.sign(blk[:, None, :] - S[None, :, :]).sum(2)       # (b, M)
        out = np.where(m > 0, 1.0, np.where(m == 0, 0.5, 0.0))
        idx = np.arange(a, a + len(blk)); out[np.arange(len(blk)), idx] = 0.0
        C[a:a + 512] = out.sum(1)
    return C


def copeland_cfp(S, t, c, h, time_limit=60, C_full=None):
    """Exact weak-first CFP of the Copeland rule (see module doc)."""
    M, n = S.shape
    if C_full is None: C_full = copeland_scores(S)
    rv = np.array([r for r in range(M) if r != t])
    m0 = pair_outcome(S, t)[rv]
    b0 = np.where(m0 > 0, 1.0, np.where(m0 == 0, 0.5, 0.0))
    Ct0 = b0.sum()
    # C_r^{-t}: Copeland score of r without the pair (r, t)
    pr_t = 1.0 - b0                                  # r's result against t
    Cm = C_full[rv] - pr_t
    need = Cm + 1.0                                  # C_r = Cm + 1 - b_r <= C_t  <=>  C_t + b_r >= Cm + 1
    if np.all(Ct0 + b0 >= need - EPS): return 0.0, np.zeros(n), dict(optimal=True, nvars=0)
    pos = {r: i for i, r in enumerate(rv)}
    cols = []   # (j, l, rival index, cost, m-gain)
    for j in range(n):
        above = np.where((S[:, j] >= S[t, j]) & (np.arange(M) != t) & (S[:, j] - S[t, j] <= h[j] + EPS))[0]
        above = above[np.argsort(S[above, j], kind="stable")]
        prev = S[t, j]
        for l, r in enumerate(above, 1):
            tie = S[r, j] == S[t, j]
            cols.append((j, l, pos[r], c[j] * (S[r, j] - prev), 1.0 if tie else 2.0)); prev = S[r, j]
    nv = len(cols)
    if nv == 0: return INF, None, dict(optimal=True, nvars=0)
    ob = np.array([x[3] for x in cols]); jv = np.array([x[0] for x in cols]); rvx = np.array([x[2] for x in cols]); gv = np.array([x[4] for x in cols])
    idx_of = {(x[0], x[1]): v for v, x in enumerate(cols)}
    touched = np.unique(rvx)                         # rivals whose pairwise result can change
    Rn = len(rv)
    # variable layout: y (nv) | w_r (Rn) | e_r (Rn) | T (1, continuous)
    iw = nv; ie = nv + Rn; iT = nv + 2 * Rn; ncol = iT + 1
    ent = []; lo = []; hi = []; nr = 0
    for (j, l), v in idx_of.items():
        if l > 1: ent += [(nr, v, 1.0), (nr, idx_of[(j, l - 1)], -1.0)]; lo.append(-np.inf); hi.append(0.0); nr += 1
    for r in touched:   # claim win / tie only if the margin supports it:  m0 + sum gain*y >= 1 - (n+1)(1-w),  >= -(n+1)(1-e)
        vs = np.where(rvx == r)[0]
        for k in vs:
            ent += [(nr, k, gv[k])]
        # w_r row
        for k in vs: ent.append((nr + 1, k, gv[k]))
        ent += [(nr, iw + r, -(n + 1.0)), (nr + 1, ie + r, -(n + 1.0))]
        lo += [-n - m0[r], -(n + 1.0) - m0[r]]; hi += [np.inf, np.inf]; nr += 2
        ent += [(nr, iw + r, 1.0), (nr, ie + r, 1.0)]; lo.append(-np.inf); hi.append(1.0); nr += 1
    # T = sum_r (w_r + .5 e_r)
    for r in range(Rn): ent += [(nr, iw + r, -1.0), (nr, ie + r, -0.5)]
    ent.append((nr, iT, 1.0)); lo.append(0.0); hi.append(0.0); nr += 1
    # rival rows (only rivals not already satisfied):  T + w_r + .5 e_r >= Cm_r + 1
    for r in np.where(Ct0 + b0 < need - EPS)[0]:
        ent += [(nr, iT, 1.0), (nr, iw + r, 1.0), (nr, ie + r, 0.5)]; lo.append(need[r]); hi.append(np.inf); nr += 1
    A = coo_matrix(([e[2] for e in ent], ([e[0] for e in ent], [e[1] for e in ent])), shape=(nr, ncol)).tocsr()
    lb = np.zeros(ncol); ub = np.ones(ncol); ub[iT] = Rn
    # untouched rivals: fixed result
    for r in range(Rn):
        if r not in set(touched.tolist()):
            lb[iw + r] = ub[iw + r] = float(m0[r] > 0); lb[ie + r] = ub[ie + r] = float(m0[r] == 0)
    integ = np.ones(ncol); integ[iT] = 0
    cobj = np.concatenate([ob, np.zeros(ncol - nv)])
    res = milp(cobj, constraints=LinearConstraint(A, np.array(lo), np.array(hi)), integrality=integ, bounds=Bounds(lb, ub),
               options=dict(time_limit=time_limit))
    if res.x is None: return INF, None, dict(optimal=(res.status == 2), status=res.status, nvars=nv)
    y = np.round(res.x[:nv]); d = np.zeros(n)
    for v in range(nv):
        if y[v] > 0.5: d[jv[v]] = max(d[jv[v]], S[rv[rvx[v]], jv[v]] - S[t, jv[v]])
    return float(c @ d), d, dict(optimal=(res.status == 0), nvars=nv, status=res.status)


# ---------- evaluation of the rules on an uplifted matrix (used by the brute-force check and the replay) ----------
def plurality_scores_eps(S2):
    return plurality_shares(S2).sum(1)


def copeland_scores_small(S2):
    return copeland_scores(S2)
