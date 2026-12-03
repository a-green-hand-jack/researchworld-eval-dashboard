"""Minimal targeted investment needed for a target model to rank first, under aggregation rules.

Setting. X is an n x m score matrix (rows models, columns tasks, higher is better). A *target*
model t may raise its own scores on chosen tasks (training on task-related data); every other
model stays fixed. t "ranks first" iff its aggregate is strictly larger than every other
model's (ties are not wins).

Investment measures
  breadth : min number of tasks that have to be raised, each to its cap level c_j
  depth   : min total score increase  sum_j (y_j - x_tj)  with x_tj <= y_j <= c_j
Caps (how far training on task-j data can lift t):
  ("top", q)  : to just above the q-th best *other* model on task j (q=1: best known score)
  ("rel", d)  : by at most d score points (scores in [0,1]) -- absolute headroom
  ("abs",)    : to the ceiling 1.0 (upper bound; unrealistic)
Rules
  score rules  ("pmean", p) p in {-inf,..,1,..,inf} (min, harmonic, geometric(shifted), mean, max),
               ("kth", q) q-th largest task score of the model (median for q=ceil((m+1)/2)).
  rank rules   "borda" (ties half credit), "plurality" (unique winners score), "condorcet", "copeland".
All solvers are exact (greedy/water-filling proofs for score rules, MILP for rank rules), except that depth for p > 1 (quadratic mean) is not implemented
(`depth_score` raises NotImplementedError; see results/solver_exactness.md);
`oracle_first` re-evaluates every returned plan from scratch and `brute_*` check them on small cases.
"""
import itertools
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csr_matrix

ETA = 1e-6          # "just above" margin for beating a competitor on a task
EPS_GEO = 0.01      # shift for the geometric / harmonic means (zeros occur)
TOL = 1e-9

# ---------------------------------------------------------------- aggregation oracle
def _pm(Y, p):
    if p == -np.inf: return Y.min(1)
    if p == np.inf: return Y.max(1)
    if p == 1: return Y.mean(1)
    Z = Y + EPS_GEO
    if p == 0: return np.exp(np.log(Z).mean(1))
    return (np.mean(Z ** p, 1)) ** (1.0 / p)

def _tie_cmp(a, b):
    return (a > b) + 0.5 * (a == b)

def aggregate(Y, rule):
    """Aggregate score of every row of Y under `rule` (larger is better)."""
    n, m = Y.shape
    if rule[0] == "pmean": return _pm(Y, rule[1])
    if rule[0] == "kth": return -np.sort(-Y, axis=1)[:, rule[1] - 1]
    if rule == "borda" or rule == "plurality":
        out = np.zeros(n)
        for j in range(m):
            col = Y[:, j]
            if rule == "borda":
                s = np.sort(col)
                lo = np.searchsorted(s, col, "left"); hi = np.searchsorted(s, col, "right")
                out += lo + 0.5 * (hi - lo - 1)
            else:
                mx = col.max(); w = col == mx
                out += w * float(w.sum() == 1)   # unique winner only
        return out
    if rule in ("condorcet", "copeland"):
        N = np.zeros((n, n))
        for j in range(m):
            N += _tie_cmp(Y[:, j][:, None], Y[:, j][None, :])
        np.fill_diagonal(N, 0)
        M = N - N.T
        if rule == "copeland":
            W = (M > 0) + 0.5 * (M == 0); np.fill_diagonal(W, 0)
            return W.sum(1)
        M2 = M.copy(); np.fill_diagonal(M2, np.inf)
        return M2.min(1)            # >0 for a Condorcet winner
    raise ValueError(rule)

def oracle_first(X, t, y, rule):
    """Does target t (with its scores replaced by y) rank strictly first under rule?"""
    Y = X.copy(); Y[t] = y
    a = aggregate(Y, rule)
    o = np.delete(a, t)
    if rule == "condorcet":
        return a[t] > 0
    return a[t] > o.max() + TOL

# ---------------------------------------------------------------- caps
def caps(X, t, cap):
    x = X[t]; O = np.delete(X, t, 0)
    if cap[0] == "top":
        q = cap[1]
        lvl = np.sort(O, axis=0)[::-1][q - 1] + ETA
        c = np.maximum(x, np.minimum(1.0, lvl))      # a score cannot exceed 1: ties at the ceiling do not win
    elif cap[0] == "rel":
        c = np.minimum(1.0, x + cap[1])
    elif cap[0] == "relvec":                      # per-task boost budget (e.g. B in sigma units)
        c = np.minimum(1.0, x + np.asarray(cap[1]))
    elif cap[0] == "vec":                         # absolute per-task cap (e.g. best score among models of at most the target's size)
        c = np.minimum(1.0, np.asarray(cap[1]))
    elif cap[0] == "abs":
        c = np.ones_like(x)
    else:
        raise ValueError(cap)
    return np.maximum(c, x)

# ---------------------------------------------------------------- score rules
def _g(p):
    """monotone separable transform; sum_j g(y_j) >= thr  <=>  pmean >= tau."""
    if p == 0: return lambda y: np.log(y + EPS_GEO)
    if p > 0: return lambda y: (y + EPS_GEO) ** p if p != 1 else y
    return lambda y: -((y + EPS_GEO) ** p)

def _threshold(X, t, rule):
    return aggregate(np.delete(X, t, 0), rule).max()

def breadth_score(X, t, rule, cap):
    """(k*, tasks) or (inf, None)."""
    x = X[t]; c = caps(X, t, cap); m = len(x); tau = _threshold(X, t, rule)
    def win(y): return aggregate(y[None], rule)[0] > tau + TOL
    if win(x): return 0, []
    if rule[0] == "kth":
        q = rule[1]; have = (x > tau + TOL).sum()
        cand = [j for j in range(m) if x[j] <= tau + TOL and c[j] > tau + TOL]
        need = q - have
        if need > len(cand): return np.inf, None
        S = cand[:need]; return need, S
    p = rule[1]
    if p == np.inf:
        j = int(np.argmax(c)); y = x.copy(); y[j] = c[j]
        return (1, [j]) if win(y) else (np.inf, None)
    if p == -np.inf:
        S = [j for j in range(m) if x[j] <= tau + TOL]
        y = x.copy(); y[S] = c[S]
        return (len(S), S) if win(y) else (np.inf, None)
    g = _g(p); gain = g(c) - g(x)
    order = np.argsort(-gain); y = x.copy(); S = []
    for j in order:
        y[j] = c[j]; S.append(int(j))
        if win(y): return len(S), S
    return np.inf, None

def depth_score(X, t, rule, cap):
    """min total increase (float, inf if infeasible) and the optimal increase vector."""
    x = X[t]; c = caps(X, t, cap); m = len(x); tau = _threshold(X, t, rule)
    def win(y): return aggregate(y[None], rule)[0] > tau + 1e-12
    if win(x): return 0.0, np.zeros(m)
    if rule[0] == "kth":
        q = rule[1]; need_lvl = tau + ETA
        have = (x > tau + TOL).sum(); need = q - have
        cand = [(need_lvl - x[j], j) for j in range(m) if x[j] <= tau + TOL and c[j] >= need_lvl]
        if need > len(cand): return np.inf, None
        cand.sort(); d = np.zeros(m)
        for cost, j in cand[:need]: d[j] = cost
        return float(d.sum()), d
    p = rule[1]
    if p == np.inf:
        lv = tau + ETA; cs = [(lv - x[j], j) for j in range(m) if c[j] >= lv]
        if not cs: return np.inf, None
        cost, j = min(cs); d = np.zeros(m); d[j] = max(cost, 0); return float(d[j]), d
    if p > 1: raise NotImplementedError("p>1 depth")
    # p <= 1: water-filling y_j = clip(lam, x_j, c_j) is the cheapest way to reach any level
    def y_of(l): return np.clip(l, x, c)
    lo, hi = x.min(), c.max()
    if not win(y_of(hi)): return np.inf, None
    for _ in range(100):
        mid = (lo + hi) / 2
        if win(y_of(mid)): hi = mid
        else: lo = mid
    d = y_of(hi) - x
    return float(d.sum()), d

class SolverLimit(RuntimeError):
    pass

# ---------------------------------------------------------------- rank rules (MILP)
def _task_levels(X, t, cap, j, full):
    """candidate raised levels of task j: values just above each competitor score in (x_tj, c_j]."""
    x = X[t, j]; c = caps(X, t, cap)[j]
    if c <= x + 1e-12: return []
    if full: return [c]
    v = np.unique(np.delete(X[:, j], t))
    v = v[(v >= x) & (v + ETA <= c + 1e-12)]
    lv = list(np.unique(np.minimum(v + ETA, c)))
    if c not in lv: lv.append(c)
    return [l for l in lv if l > x + 1e-12]

def _column_effects(X, t, j, level, rule):
    """change of every model's rule-component when t's score on task j moves to `level`.
    Additive rules: vector over models (index t = target). Pairwise: vector over k != t of the
    change of margin M_tk (in half-task units 2*M) -- returned as (dt, dk)."""
    n = X.shape[0]; col = X[:, j].copy(); x0 = col[t]; col2 = col.copy(); col2[t] = level
    def contrib(c):
        if rule == "borda":
            s = np.sort(c); lo = np.searchsorted(s, c, "left"); hi = np.searchsorted(s, c, "right")
            return lo + 0.5 * (hi - lo - 1)
        mx = c.max(); w = c == mx; return w.astype(float) * (w.sum() == 1)
    return contrib(col2) - contrib(col)

def _rank_problem(X, t, rule, cap, mode, cost=None, kmax=None, tlimit=60):
    """Build and solve the MILP. mode 'breadth' (one level per task = cap, minimise #tasks) or
    'depth' (choose a level per task, minimise sum of increases). Returns (value, y).
    Optional (depth mode): cost(j, delta) = price of raising task j by delta (default delta; any increasing function
    keeps the breakpoint levels exact); kmax = at most kmax tasks raised (frontier C(k))."""
    n, m = X.shape; x = X[t]
    others = [i for i in range(n) if i != t]
    # variable groups: (task j, level l, cost)
    var = []
    for j in range(m):
        for l in _task_levels(X, t, cap, j, full=(mode == "breadth")):
            var.append((j, l, 1.0 if mode == "breadth" else (l - x[j] if cost is None else cost(j, l - x[j]))))
    V = len(var)
    base = aggregate(X, rule)
    if rule in ("borda", "plurality"):
        margin = 0.5 if rule == "borda" else 1.0
        D = np.zeros((n, V))                         # effect of each plan on every model's score
        for v, (j, l, _) in enumerate(var):
            D[:, v] = _column_effects(X, t, j, l, rule)
        A = D[t][None, :] - D[others]                # score_t - score_i, change
        rhs = margin - (base[t] - base[others])
        cons = [LinearConstraint(csr_matrix(A), rhs, np.inf)]
        extra_int = V
    else:                                           # condorcet / copeland through pairwise margins
        K = len(others)
        B = np.zeros((K, V))                         # change of 2*M_tk
        M0 = np.zeros(K)
        for kk, k in enumerate(others):
            M0[kk] = np.sum(2 * _tie_cmp(x, X[k]) - 1)
        for v, (j, l, _) in enumerate(var):
            old = 2 * _tie_cmp(x[j], X[others, j]) - 1
            new = 2 * _tie_cmp(l, X[others, j]) - 1
            B[:, v] = new - old
        if rule == "condorcet":
            cons = [LinearConstraint(csr_matrix(B), 0.5 - M0, np.inf)]   # M_tk >= 0.5 half-task grid
            extra_int = V
        else:
            # copeland: binaries g_k (t strictly beats k), h_k (t beats-or-ties k); w_k = (g+h)/2
            Wm = np.zeros((n, n))
            Y = X
            Nm = np.zeros((n, n))
            for jj in range(m): Nm += _tie_cmp(Y[:, jj][:, None], Y[:, jj][None, :])
            np.fill_diagonal(Nm, 0); Mm = Nm - Nm.T
            Wb = (Mm > 0) + 0.5 * (Mm == 0); np.fill_diagonal(Wb, 0)
            C0 = Wb.sum(1)
            # others' Copeland excluding the pair with t:
            Cother = np.array([C0[k] - Wb[k, t] for k in others])
            # unknown binaries: V plan vars + K g + K h
            nv = V + 2 * K
            Mfull = lambda: None
            rows, lb, ub = [], [], []
            # g_k=1 => M_tk>=0.5 : M0+B b >= 0.5 - Big(1-g)  ->  B b - Big g >= 0.5 - M0 - Big
            Big = 2 * m + 2
            Bd = csr_matrix(B)
            from scipy.sparse import hstack, identity, vstack
            Ik = identity(K, format="csr")
            Z = csr_matrix((K, K))
            cg = hstack([Bd, -Big * Ik, Z]); lg = 0.5 - M0 - Big
            ch = hstack([Bd, Z, -Big * Ik]); lh = -M0 - Big - 0.0
            # beats Copeland of every other k: w_t - (Cother_k + 1 - w_k) >= 0.5
            # w_t = sum_k (g_k+h_k)/2 ; w_k = (g_k+h_k)/2
            gt = np.hstack([np.zeros(V), 0.5 * np.ones(K), 0.5 * np.ones(K)])
            R = np.tile(gt, (K, 1))
            idx = np.arange(K)
            R[idx, V + idx] += 0.5; R[idx, V + K + idx] += 0.5
            lcop = 0.5 + Cother + 1.0 - 0.0
            cons = [LinearConstraint(vstack([cg, ch]).tocsr(), np.concatenate([lg, lh]), np.inf),
                    LinearConstraint(csr_matrix(R), lcop, np.inf)]
            extra_int = nv
    # at most one level per task
    nv_total = V if not (rule == "copeland") else V + 2 * (n - 1)
    Gm = np.zeros((m, nv_total))
    for v, (j, l, _) in enumerate(var): Gm[j, v] = 1
    cons.append(LinearConstraint(csr_matrix(Gm), -np.inf, 1))
    if kmax is not None:
        Km = np.zeros((1, nv_total)); Km[0, :V] = 1
        cons.append(LinearConstraint(csr_matrix(Km), -np.inf, kmax))
    cvec = np.zeros(nv_total); cvec[:V] = [c_ for (_, _, c_) in var]
    if V == 0: return np.inf, None
    res = milp(cvec, constraints=cons, integrality=np.ones(nv_total), bounds=Bounds(0, 1),
               options={"time_limit": tlimit, "mip_rel_gap": 0.0})
    if res.status == 1: raise SolverLimit("MILP time limit (unproven)")
    if res.status != 0 or res.x is None: return np.inf, None
    y = x.copy(); b = np.round(res.x[:V]).astype(int)
    for v in np.nonzero(b)[0]:
        j, l, _ = var[v]; y[j] = l
    return float(res.fun), y

def breadth_rank(X, t, rule, cap):
    if oracle_first(X, t, X[t], rule): return 0, X[t].copy()
    val, y = _rank_problem(X, t, rule, cap, "breadth")
    if y is not None: assert oracle_first(X, t, y, rule), "MILP plan fails the oracle"
    return val, y

def depth_rank(X, t, rule, cap, cost=None, kmax=None, tlimit=60):
    if oracle_first(X, t, X[t], rule): return 0.0, X[t].copy()
    val, y = _rank_problem(X, t, rule, cap, "depth", cost=cost, kmax=kmax, tlimit=tlimit)
    if y is not None: assert oracle_first(X, t, y, rule), "MILP plan fails the oracle"
    return val, y

# ---------------------------------------------------------------- dispatch
RANK_RULES = ("borda", "plurality", "condorcet", "copeland")

def breadth(X, t, rule, cap):
    b = (breadth_rank if rule in RANK_RULES else breadth_score)(X, t, rule, cap)[0]
    return b if np.isinf(b) else int(round(b))

def depth(X, t, rule, cap):
    if rule in RANK_RULES: return depth_rank(X, t, rule, cap)[0]
    return depth_score(X, t, rule, cap)[0]

# ---------------------------------------------------------------- brute force (small cases)
def brute_breadth(X, t, rule, cap):
    m = X.shape[1]; c = caps(X, t, cap)
    if rule in RANK_RULES or True:
        # same cap semantics as the solvers (full boost to c_j on chosen tasks)
        for k in range(m + 1):
            for S in itertools.combinations(range(m), k):
                y = X[t].copy(); y[list(S)] = c[list(S)]
                if oracle_first(X, t, y, rule): return k
    return np.inf

def brute_depth(X, t, rule, cap, grid=None):
    """enumerate levels per task from the same breakpoint sets as the MILP (exact for rank rules)."""
    m = X.shape[1]; x = X[t]
    lv = []
    for j in range(m):
        L = _task_levels(X, t, cap, j, full=False)
        lv.append([x[j]] + L)
    best = np.inf
    for combo in itertools.product(*lv):
        y = np.array(combo)
        cost = (y - x).sum()
        if cost < best and oracle_first(X, t, y, rule): best = cost
    return best
