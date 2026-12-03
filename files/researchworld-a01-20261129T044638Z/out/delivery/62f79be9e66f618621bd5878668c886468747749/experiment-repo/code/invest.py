"""Minimum targeted investment for a target model to become strictly first under an aggregation rule.

Setting.  S is an n x m score matrix (rows models, columns sub-datasets); t is the target row.
The developer may raise the target's scores, s'_j in [s_j, u_j] (u_j = per-task ceiling, e.g. s_j + delta),
leaving all other rows fixed.  We compute, *exactly*,
  K  = min number of sub-datasets whose score is raised  (breadth)
  B  = min total raise  sum_j (s'_j - s_j)  in score points (depth)
such that the target is strictly first under the rule.  inf = unreachable under the ceilings.

Rules: ('pm', p)   weighted power mean (p=1 mean, 0 geometric, -1 harmonic, -inf min, +inf max)
       ('q', o)    o-th smallest score (o=(m+1)//2 median, o=1 min, o=m max)
       ('borda',)  mean rank / mean win-rate (ties count 1/2)
       ('plural',) number of sub-datasets on which the model is strictly best
       ('copeland',) number of rivals beaten by pairwise majority over sub-datasets (ties 1/2)
       ('condorcet',) beats every rival by pairwise majority
"""
import math
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix, csr_matrix

MIP_GAP = 1e-3   # relative optimality gap accepted from the MILP solver for rank-based rules (reported)
EPS = 1e-9      # strictness margin for "passing" a rival score
TOL = 1e-12
INF = math.inf


# ---------------------------------------------------------------- aggregates (also used as test oracle)
def phi(x, p):
    if p == 0: return np.log(np.maximum(x, 1e-300))
    if p == -INF: return -x
    if p == INF: return x
    return np.sign(p) * np.power(np.maximum(x, 1e-300), p) if p != 1 else x

def pm_value(S, p, w=None):
    S = np.atleast_2d(S); m = S.shape[1]
    w = np.ones(m) if w is None else np.asarray(w, float)
    w = w / w.sum()
    if p == INF: return S.max(1)
    if p == -INF: return S.min(1)
    if p == 0: return np.exp((np.log(np.maximum(S, 1e-300)) * w).sum(1))
    return np.power((np.power(np.maximum(S, 1e-300), p) * w).sum(1), 1.0 / p)

def q_value(S, o):
    return np.sort(np.atleast_2d(S), axis=1)[:, o - 1]

def pair_matrix(S):
    """A[i,k,j]: 1 if i strictly above k on j, 0.5 tie."""
    d = S[:, None, :] - S[None, :, :]
    return (d > 0) + 0.5 * (d == 0)

def borda(S):
    n, m = S.shape
    out = np.zeros(n)
    for j in range(m):
        c = S[:, j]
        out += (c[:, None] > c[None, :]).sum(1) + 0.5 * ((c[:, None] == c[None, :]).sum(1) - 1)
    return out

def plural(S):
    n, m = S.shape; out = np.zeros(n)
    top = S.max(0)
    for j in range(m):
        k = np.flatnonzero(S[:, j] == top[j])
        if len(k) == 1: out[k] += 1.0        # ties for the top give nobody a win
    return out

def copeland(S):
    return _pairwise(S)[1].astype(float)

_PW = {}
def _pairwise(S):
    """pairwise majority wins W[i,k] (ties 1/2) and Copeland score of every model, cached per matrix."""
    import hashlib
    key = (S.shape, hashlib.md5(np.ascontiguousarray(S).tobytes()).hexdigest())
    if key not in _PW:
        _PW.clear()
        n, m = S.shape
        W = np.zeros((n, n), np.float32)
        for j in range(m):
            c = S[:, j]
            W += (c[:, None] > c[None, :]) + 0.5 * (c[:, None] == c[None, :])
        np.fill_diagonal(W, m / 2)
        h = m / 2
        C = (W > h).sum(1) + 0.5 * (W == h).sum(1) - 0.5
        _PW[key] = (W, C)
    return _PW[key]

def condorcet_count(S):
    W = _pairwise(S)[0].copy(); np.fill_diagonal(W, 0)
    return (W > S.shape[1] / 2).sum(1).astype(float)

def scores(S, rule, w=None):
    """Higher is better; the model with strictly highest value is the winner."""
    k = rule[0]
    if k == "pm": return pm_value(S, rule[1], w)
    if k == "q": return q_value(S, rule[1])
    if k == "borda": return borda(S)
    if k == "plural": return plural(S)
    if k == "copeland": return copeland(S)
    if k == "condorcet": return condorcet_count(S)
    raise ValueError(rule)

def is_first(S, t, rule, w=None):
    v = scores(S, rule, w)
    if rule[0] == "condorcet":
        return v[t] == S.shape[0] - 1
    return v[t] > np.delete(v, t).max() + 1e-12


# ---------------------------------------------------------------- score-based rules
def _mk(S, t):
    s = S[t].copy(); R = np.delete(S, t, axis=0); return s, R

def pm_phi(x, p):
    if p == 0: return np.log(np.maximum(x, 1e-300))
    return np.power(np.maximum(x, 1e-300), p) / p

def _pm_target(R, p, w):
    return pm_value(R, p, w).max()

def K_pm(S, t, u, p, w=None):
    """min #tasks to raise (fully to ceiling) for power-mean rule: separable -> sort gains."""
    s, R = _mk(S, t); m = len(s)
    w = np.ones(m) if w is None else np.asarray(w, float); wn = w / w.sum()
    Astar = _pm_target(R, p, wn)
    if p == INF:   # max
        ok = u >= Astar - TOL
        return (0 if s.max() > Astar + TOL else (1 if ok.any() else INF))
    if p == -INF:  # min: all tasks at or below Astar must be lifted above it
        need = s <= Astar + TOL
        if (u[need] < Astar - TOL).any(): return INF
        return int(need.sum())
    cur = (wn * pm_phi(s, p)).sum(); tgt = wn.dot(pm_phi(np.array([Astar] * m), p))
    if cur > tgt + TOL: return 0
    gain = np.sort(wn * (pm_phi(u, p) - pm_phi(s, p)))[::-1]
    c = cur + np.cumsum(gain)
    k = np.flatnonzero(c > tgt + TOL)
    return int(k[0] + 1) if len(k) else INF

def B_pm(S, t, u, p, w=None):
    """min total raise for power-mean rule, p <= 1 (concave): dual bisection / greedy for p=1."""
    s, R = _mk(S, t); m = len(s)
    w = np.ones(m) if w is None else np.asarray(w, float); wn = w / w.sum()
    Astar = _pm_target(R, p, wn)
    if p == INF or p > 1: raise NotImplementedError
    if p == -INF:
        need = s <= Astar + TOL
        if (u[need] < Astar - TOL).any(): return INF
        return float(((Astar + EPS) - s[need]).sum())
    f = lambda x: (wn * pm_phi(x, p)).sum()
    tgt = wn.dot(pm_phi(np.array([Astar] * m), p))
    if f(s) > tgt + TOL: return 0.0
    if f(u) <= tgt + TOL: return INF
    if p == 1:   # linear: raise heaviest tasks first
        gap = tgt - f(s) + TOL
        tot = 0.0
        for j in np.argsort(-wn):
            h = u[j] - s[j]; use = min(h, gap / wn[j]); tot += use; gap -= use * wn[j]
            if gap <= 1e-15: break
        return tot
    # concave separable: s'_j(lam) = clip(x : wn_j * x^(p-1) = lam, s_j, u_j)  (p=0: wn_j / x = lam)
    def lift(lam):
        x = (wn / lam) ** (1.0 / (1.0 - p))
        return np.clip(x, s, u)
    lo, hi = 1e-12, 1e12
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        if f(lift(mid)) > tgt + TOL: lo = mid
        else: hi = mid
    return float((lift(lo) - s).sum())

def _qpass(s, u, Astar, o):
    m = len(s); r = m - o + 1
    above = s > Astar + TOL
    c0 = int(above.sum())
    if c0 >= r: return 0, []
    cand = np.flatnonzero(~above & (u >= Astar - TOL))
    if c0 + len(cand) < r: return INF, None
    cost = (Astar + EPS) - s[cand]
    order = np.argsort(cost)[: r - c0]
    return r - c0, cost[order]

def K_q(S, t, u, o):
    s, R = _mk(S, t)
    return _qpass(s, u, q_value(R, o).max(), o)[0]

def B_q(S, t, u, o, cost_cfg=None):
    s, R = _mk(S, t)
    Astar = q_value(R, o).max()
    k, c = _qpass(s, u, Astar, o)
    if k == INF: return INF
    if k == 0: return 0.0
    if cost_cfg is None: return float(np.sum(c))
    m = len(s); above = s > Astar + TOL
    cand = np.flatnonzero(~above & (u >= Astar - TOL))
    cc = np.array([_lvl_cost(Astar + EPS - s[j], j, cost_cfg) for j in cand])
    return float(np.sort(cc)[:k].sum())


# ---------------------------------------------------------------- rank-based rules via ILP
def _lvl_cost(d, j, cfg):
    """cost of raising task j by d score units: (c_j d)^gamma (default: d, i.e. points of score)"""
    if cfg is None: return d
    c, g = cfg
    return (c[j] * d) ** g

def _rank_model(S, t, u, rule, objective, time_limit=60, kmax=None, cost_cfg=None, groups=None, bcap=1.0):
    """Mixed-integer program for borda / plural / copeland / condorcet.
    objective 'K': x_j = 1 if task j is raised (to its ceiling), 'B': cumulative pass variables z_{j,i}.
    groups (array of labels per task): bundled plans, every task of a group is lifted by one common amount lam_g <= bcap;
    objective 'K' counts the groups lifted, objective 'B' is sum_g |g| lam_g (score units, caps not netted)."""
    s, R = _mk(S, t); n1, m = R.shape
    # per-task passable rivals (rival above or tied with target, score <= u_j)
    var = []; ncol = 0
    # structure: for task j, ordered list of rivals (ascending score) that are >= s_j and passable
    tasks = []
    for j in range(m):
        idx = np.flatnonzero((R[:, j] >= s[j]) & (R[:, j] <= u[j] + TOL))
        idx = idx[np.argsort(R[idx, j], kind="stable")]
        tasks.append(idx)
    kind = rule[0]
    # target / rival base scores on full matrix
    base = scores(S, rule) if kind != "copeland" else None
    # ---- variables
    cols = {}                               # name -> index
    def newvar(name):
        nonlocal ncol; cols[name] = ncol; ncol += 1; return ncol - 1
    cost = []; integrality = []; lb = []; ub = []
    def add(name, c, integ, lo=0.0, hi=1.0):
        newvar(name); cost.append(c); integrality.append(integ); lb.append(lo); ub.append(hi)
    if kind == "plural":
        top = R.max(0)
        for j in range(m):
            if s[j] > top[j]: continue                    # already strictly best (handled in constants)
            if top[j] <= u[j] + TOL:
                c = 1.0 if objective == "K" else _lvl_cost(top[j] - s[j] + EPS, j, cost_cfg)
                add(("y", j), 0.0 if groups is not None else c, 1)
    else:
        for j in range(m):
            idx = tasks[j]
            if objective == "K":
                if len(idx): add(("x", j), 0.0 if groups is not None else 1.0, 1)
            else:
                prev = 0.0
                for i, r in enumerate(idx):
                    d = _lvl_cost((R[r, j] - s[j]) + EPS, j, cost_cfg)
                    add(("z", j, i), 0.0 if groups is not None else d - prev, 1); prev = d
    glist = []
    if groups is not None:
        groups = np.asarray(groups); glist = list(dict.fromkeys(groups.tolist()))
        for g in glist:
            if objective == "K": add(("G", g), 1.0, 1)
            else: add(("L", g), float((groups == g).sum()), 0, 0.0, float(bcap))
    if kind in ("copeland", "condorcet"):
        for r in range(n1):
            add(("y", r), 0.0, 1)
            if kind == "copeland": add(("v", r), 0.0, 1)
    rows, lo_, hi_ = [], [], []
    def row(coefs, lo, hi):
        rows.append(coefs); lo_.append(lo); hi_.append(hi)
    # z chain
    if objective == "B" and kind != "plural":
        for j in range(m):
            for i in range(1, len(tasks[j])):
                row({cols[("z", j, i)]: 1.0, cols[("z", j, i - 1)]: -1.0}, -np.inf, 0.0)
    if kmax is not None and objective == "B":      # at most kmax tasks raised
        if kind == "plural":
            row({cols[("y", j)]: 1.0 for j in range(m) if ("y", j) in cols}, -np.inf, float(kmax))
        else:
            xs = {}
            for j in range(m):
                if len(tasks[j]):
                    add(("x", j), 0.0, 1); xs[j] = cols[("x", j)]
                    for i in range(len(tasks[j])): row({cols[("z", j, i)]: 1.0, xs[j]: -1.0}, -np.inf, 0.0)
            row({v: 1.0 for v in xs.values()}, -np.inf, float(kmax))
    if groups is not None:
        for j in range(m):
            g = groups[j]
            if kind == "plural":
                if ("y", j) not in cols: continue
                if objective == "K": row({cols[("y", j)]: 1.0, cols[("G", g)]: -1.0}, -np.inf, 0.0)
                else: row({cols[("L", g)]: 1.0, cols[("y", j)]: -(top[j] - s[j] + EPS)}, 0.0, np.inf)
            elif objective == "K":
                if ("x", j) in cols: row({cols[("x", j)]: 1.0, cols[("G", g)]: -1.0}, -np.inf, 0.0)
            else:
                for i, r in enumerate(tasks[j]):
                    row({cols[("L", g)]: 1.0, cols[("z", j, i)]: -(R[r, j] - s[j] + EPS)}, 0.0, np.inf)
    # pass indicator for (task j, rival position) -> coef on variable
    def pass_var(j, i):
        return cols[("x", j)] if objective == "K" else cols[("z", j, i)]
    # a[j][r]: weight of passing rival r on task j
    pos = {}                                  # (j, r) -> position i
    for j in range(m):
        for i, r in enumerate(tasks[j]): pos[(j, r)] = i
    a = lambda j, r: 1.0 if R[r, j] > s[j] else 0.5

    if kind == "plural":
        Tt0 = float((s > R.max(0)).sum())
        top = R.max(0)
        ysets = {j: cols[("y", j)] for j in range(m) if ("y", j) in cols}
        # rival credit alpha_{jr} when t not top on j
        ntop = [int(np.sum(R[:, j] == top[j])) for j in range(m)]
        for r in range(n1):
            cr0, coef = 0.0, {}
            for j in range(m):
                if s[j] >= top[j]: continue
                if R[r, j] == top[j] and ntop[j] == 1:
                    al = 1.0
                    cr0 += al
                    if j in ysets: coef[ysets[j]] = coef.get(ysets[j], 0.0) + al
            # T_t - C_r = Tt0 + sum y - (cr0 - sum al*y) >= margin
            c2 = {cc: 0.0 for cc in ysets.values()}
            for j, cc in ysets.items():
                c2[cc] = 1.0 + coef.get(cc, 0.0)
            row(c2, 1e-3 - (Tt0 - cr0), np.inf)
    else:
        # total gain G and per-rival loss L_r in terms of pass variables
        Gc = {}; Lc = [dict() for _ in range(n1)]
        for j in range(m):
            for i, r in enumerate(tasks[j]):
                v = pass_var(j, i); w_ = a(j, r)
                Gc[v] = Gc.get(v, 0.0) + w_
                Lc[r][v] = Lc[r].get(v, 0.0) + w_
        if kind == "borda":
            vb = scores(S, ("borda",))
            Bt0 = vb[t]; Br0 = np.delete(vb, t)
            for r in range(n1):
                need = Br0[r] - Bt0 + 0.25
                if need <= 0: continue
                coefs = dict(Gc)
                for v, w_ in Lc[r].items(): coefs[v] = coefs.get(v, 0.0) + w_
                row(coefs, need, np.inf)
        else:
            Wf = ((s[None, :] > R).sum(1) + 0.5 * (s[None, :] == R).sum(1)).astype(float)
            half = m / 2.0
            for r in range(n1):
                yv = cols[("y", r)]
                coefs = dict(Lc[r]); coefs[yv] = coefs.get(yv, 0.0) - (half + 0.5)
                row(coefs, -Wf[r], np.inf)                        # W_r + gain >= (m/2+1/2) y_r
                if kind == "copeland":
                    vv = cols[("v", r)]
                    coefs = dict(Lc[r]); coefs[vv] = half
                    row(coefs, half - Wf[r], np.inf)              # W_r + gain >= (m/2)(1 - v_r)
                    row({yv: 1.0, vv: 1.0}, -np.inf, 1.0)
            if kind == "condorcet":
                for r in range(n1): ub[cols[("y", r)]] = 1.0; lb[cols[("y", r)]] = 1.0
            else:
                # Copeland margin vs each rival.  C_t = sum y + .5 sum(1-y-v);  C_r = C0_r + v_r + .5(1-y_r-v_r)
                Wfull, Cfull = _pairwise(S)
                others = np.delete(np.arange(S.shape[0]), t)
                wrt = Wfull[others, t]                      # W of rival r against the target (before lifting)
                C0 = Cfull[others] - ((wrt > half) + 0.5 * (wrt == half))
                for r in np.flatnonzero(Wf > half):          # already beaten pairwise; lifting only helps
                    lb[cols[("y", r)]] = 1.0; ub[cols[("v", r)]] = 0.0
                add("Y", 0.0, 0, 0.0, float(n1)); add("V", 0.0, 0, 0.0, float(n1))
                Yc, Vc = cols["Y"], cols["V"]
                rowc = {Yc: 1.0}
                for r in range(n1): rowc[cols[("y", r)]] = -1.0
                row(rowc, 0.0, 0.0)
                rowc = {Vc: 1.0}
                for r in range(n1): rowc[cols[("v", r)]] = -1.0
                row(rowc, 0.0, 0.0)
                for r in range(n1):
                    # C_t - C_r = (n1 + Y - V)/2 - C0_r - 1/2 - v_r/2 + y_r/2 >= 1/4
                    row({Yc: 0.5, Vc: -0.5, cols[("v", r)]: -0.5, cols[("y", r)]: 0.5},
                        0.25 + C0[r] + 0.5 - n1 / 2.0, np.inf)
    nr = len(rows)
    if ncol == 0:
        return 0.0 if _first_now(S, t, rule) else INF
    Amat = lil_matrix((nr, ncol))
    for i, c in enumerate(rows):
        for k, v in c.items(): Amat[i, k] = v
    cons = [LinearConstraint(csr_matrix(Amat), np.array(lo_), np.array(hi_))] if nr else []
    res = milp(np.array(cost), constraints=cons, integrality=np.array(integrality),
               bounds=Bounds(np.array(lb), np.array(ub)), options={"time_limit": time_limit, "mip_rel_gap": MIP_GAP})
    return res

def _first_now(S, t, rule):
    return is_first(S, t, rule)

def invest_rank(S, t, u, rule, objective, time_limit=60, kmax=None, cost_cfg=None, groups=None, bcap=1.0):
    """returns (value, status): value inf if infeasible; status 'opt' | 'limit'."""
    if is_first(S, t, rule): return 0.0, "opt"
    res = _rank_model(S, t, u, rule, objective, time_limit, kmax, cost_cfg, groups, bcap)
    if not hasattr(res, "status"): return res, "opt"
    if res.status == 0: return float(res.fun), "opt"
    if res.status == 2: return INF, "opt"
    if res.status == 1 and res.x is not None: return float(res.fun), "limit"
    return INF, "limit"

# ---------------------------------------------------------------- dispatcher
def B_lin_cost(S, t, u, w, cost_cfg):
    """linear rule, cost sum_j (c_j delta_j)^gamma with gamma in {1, 2}: greedy / water-filling"""
    s, R = _mk(S, t); m = len(s)
    w = np.ones(m) if w is None else np.asarray(w, float); wn = w / w.sum()
    gap = _pm_target(R, 1, wn) - wn.dot(s) + TOL
    if gap <= TOL: return 0.0
    h = u - s; c, g = cost_cfg
    if wn.dot(h) < gap: return INF
    if g == 1:
        tot, rem = 0.0, gap
        for j in np.argsort(-(wn / c)):
            use = min(h[j], rem / wn[j]); tot += c[j] * use; rem -= wn[j] * use
            if rem <= 1e-15: break
        return tot
    if g == 2:
        lo, hi = 0.0, 1e12
        for _ in range(300):
            lam = 0.5 * (lo + hi)
            dl = np.minimum(h, lam * wn / c ** 2)
            if wn.dot(dl) >= gap: hi = lam
            else: lo = lam
        dl = np.minimum(h, hi * wn / c ** 2)
        return float(((c * dl) ** 2).sum())
    raise NotImplementedError

def B_pm_kmax(S, t, u, w, kmax):
    """linear rule (p=1, weights w): least total raise using at most kmax tasks (small MILP)."""
    s, R = _mk(S, t); m = len(s)
    w = np.ones(m) if w is None else np.asarray(w, float); wn = w / w.sum()
    Astar = _pm_target(R, 1, wn)
    gap = Astar - wn.dot(s)
    if gap < -TOL: return 0.0
    h = u - s
    # variables: d_1..d_m, x_1..x_m
    c = np.r_[np.ones(m), np.zeros(m)]
    A1 = np.r_[wn, np.zeros(m)][None, :]
    A2 = np.hstack([np.eye(m), -np.diag(h)])
    A3 = np.r_[np.zeros(m), np.ones(m)][None, :]
    cons = [LinearConstraint(A1, gap + TOL, np.inf), LinearConstraint(A2, -np.inf, 0.0),
            LinearConstraint(A3, -np.inf, float(kmax))]
    res = milp(c, constraints=cons, integrality=np.r_[np.zeros(m), np.ones(m)],
               bounds=Bounds(np.zeros(2 * m), np.r_[h, np.ones(m)]))
    return float(res.fun) if res.status == 0 else INF

def _ceil(u, s):
    """ceilings with an EPS slack so that reaching a rival's score exactly can pass it, except at the score ceiling 1:
    nothing can exceed a rival that already sits at 1 (only tie), so the ceiling stays just below 1"""
    u = np.maximum(np.asarray(u, float), s)
    return np.where(u >= 1.0 - TOL, np.maximum(1.0 - EPS, s), u + EPS)

def invest(S, t, u, rule, objective="K", w=None, time_limit=60, kmax=None, cost_cfg=None):
    """minimum investment for target t. Returns (value, status).
    objective 'K': fewest tasks raised; 'B': least total raise (optionally with at most kmax tasks raised)."""
    u = _ceil(u, S[t])
    k = rule[0]
    if cost_cfg is not None:
        if objective != "B" or kmax is not None: raise NotImplementedError
        if k == "pm":
            if rule[1] != 1: raise NotImplementedError
            return B_lin_cost(S, t, u, w, cost_cfg), "opt"
        if k == "q": return B_q(S, t, u, rule[1], cost_cfg), "opt"
    if k == "pm":
        if objective == "B" and kmax is not None:
            if rule[1] != 1: raise NotImplementedError("breadth-limited depth only for the linear rule")
            return B_pm_kmax(S, t, u, w, kmax), "opt"
        v = K_pm(S, t, u, rule[1], w) if objective == "K" else B_pm(S, t, u, rule[1], w)
        return float(v), "opt"
    if k == "q":
        if objective == "B" and kmax is not None and K_q(S, t, u, rule[1]) > kmax: return INF, "opt"
        v = K_q(S, t, u, rule[1]) if objective == "K" else B_q(S, t, u, rule[1])
        return float(v), "opt"
    return invest_rank(S, t, u, rule, objective, time_limit, kmax, cost_cfg)
