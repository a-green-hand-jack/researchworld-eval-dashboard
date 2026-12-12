"""Exact (and verified) minimum-investment solvers for cardinal rules.

Problem: given score matrix S (M x n), target t, per-task spread sigma, ceilings u,
cost curvature gamma and cost space ('score' | 'logit'), find the cheapest x >= s_t (x_j <= u_j)
so that t is ranked <= r under the rule (ties against t). Cost is the infimum (strictness is
enforced by an eta slack only when a solution is re-ranked in `verify`).

cost_j(x) = ((phi(x) - phi(s_j)) / sig_j)^gamma, phi = identity (score) or clipped logit (logit).
"""
import numpy as np

from . import rules as R

EPS_LOGIT = 0.005
INF = np.inf


def phi(x, space):
    if space == "score":
        return np.asarray(x, float)
    xc = np.clip(x, EPS_LOGIT, 1 - EPS_LOGIT)
    return np.log(xc / (1 - xc))


class Inst:
    """A target-t problem instance."""

    def __init__(self, S, t, sigma, u, gamma=2.0, space="score", r=1, cache=None):
        self.cache = cache if cache is not None else {}
        self.S, self.t, self.sigma, self.gamma, self.space, self.r = S, t, np.asarray(sigma, float), gamma, space, r
        self.s = S[t].astype(float)
        self.u = np.maximum(np.asarray(u, float), self.s)
        self.rivals = np.delete(np.arange(S.shape[0]), t)
        self.n = S.shape[1]
        self.ph_s = phi(self.s, space)

    def cost_task(self, j, x):
        """cost of moving task j from s_j to x (x >= s_j); vectorised over x."""
        d = np.maximum(phi(x, self.space) - self.ph_s[j], 0.0)
        return (d / self.sigma[j]) ** self.gamma

    def cost_vec(self, x):
        d = np.maximum(phi(x, self.space) - self.ph_s, 0.0)
        return np.sum((d / self.sigma) ** self.gamma)

    def threshold(self, rule):
        """Aggregate value t must strictly exceed for rank <= r (cardinal rules)."""
        key = ("agg", rule)
        if key not in self.cache:
            self.cache[key] = R.aggregate(self.S, rule)
        a = np.delete(self.cache[key], self.t)
        r = min(self.r, len(a))
        return -np.partition(-a, r - 1)[r - 1]


def _ginfo(p):
    """g, g' (increasing, concave for p<=1) with sum g(x_j) >= T <=> M_p(x) >= m."""
    if p == 1:
        return (lambda x: x), (lambda x: np.ones_like(x)), (lambda m, n: n * m)
    if p == 0:
        f = lambda x: np.log(np.maximum(x, R.EPS_G))
        return f, (lambda x: 1.0 / np.maximum(x, R.EPS_G)), (lambda m, n: n * np.log(max(m, R.EPS_G)))
    if p > 0:
        return (lambda x: x ** p), (lambda x: p * np.maximum(x, 1e-12) ** (p - 1)), (lambda m, n: n * m ** p)
    f = lambda x: -(np.maximum(x, R.EPS_G) ** p)
    return f, (lambda x: -p * np.maximum(x, R.EPS_G) ** (p - 1)), (lambda m, n: -n * max(m, R.EPS_G) ** p)


def _result(inst, x, cost, **info):
    x = np.asarray(x, float)
    return dict(cost=cost, x=x, delta=x - inst.s, feasible=np.isfinite(cost), **info)


# ------------------------------------------------------------------ mean (closed form)
def solve_mean(inst, w=None):
    """(Weighted) mean rule, score space. gamma>1: water-filling (KKT delta_j ~ (w_j sigma_j^g)^{1/(g-1)});
    gamma=1: fractional knapsack by w_j sigma_j. w sums to 1 (default uniform)."""
    assert inst.space == "score"
    n, s, u, sg, g = inst.n, inst.s, inst.u, inst.sigma, inst.gamma
    w = np.full(n, 1.0 / n) if w is None else np.asarray(w, float)
    rule = ("pm", 1) if w is None else ("wm", tuple(w))
    m = inst.threshold(("wm", tuple(w)))
    G = m - w @ s                       # weighted points needed
    if G <= 0:
        return _result(inst, s, 0.0, threshold=m)
    cap = u - s
    wcap = w * cap
    if wcap.sum() < G - 1e-15:
        return _result(inst, s, INF, threshold=m)
    if g == 1:
        d = np.zeros(n)
        left = G
        for j in np.argsort(-(w * sg)):
            take = min(wcap[j], left)
            d[j] = take / w[j]
            left -= take
            if left <= 1e-18:
                break
    else:
        a = (w * sg ** g) ** (1.0 / (g - 1.0))
        f = lambda lam: (w * np.minimum(cap, lam * a)).sum()
        lo, hi = 0.0, 1.0
        while f(hi) < G:
            hi *= 2
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if f(mid) < G else (lo, mid)
        d = np.minimum(cap, hi * a)
    x = s + d
    return _result(inst, x, inst.cost_vec(x), threshold=m)


# -------------------------------------------------- power means p<=1, score space: convex
def solve_pm_convex(inst, p):
    """Lagrangian / bisection for p<=1 power means (concave constraint), score cost, gamma>=1."""
    assert inst.space == "score" and p <= 1
    if p == 1 and inst.gamma > 1:
        return solve_mean(inst)
    if p == 1:
        return solve_mean(inst)
    n, s, u, sg, gm = inst.n, inst.s, inst.u, inst.sigma, inst.gamma
    g, gp, Tf = _ginfo(p)
    m = inst.threshold(("pm", p))
    T = Tf(m, n)
    if g(s).sum() >= T:
        return _result(inst, s, 0.0, threshold=m)
    if g(u).sum() < T:
        return _result(inst, s, INF, threshold=m)

    def x_of(lam):
        # per task: minimise ((x-s)/sg)^gm - lam g(x) on [s,u] -> root of derivative (increasing in x)
        lo, hi = s.copy(), u.copy()
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            d = gm * np.maximum(mid - s, 0) ** (gm - 1) / sg ** gm - lam * gp(mid)
            pos = d > 0
            hi = np.where(pos, mid, hi)
            lo = np.where(pos, lo, mid)
        x = 0.5 * (lo + hi)
        # if derivative at u still negative -> x = u
        du = gm * np.maximum(u - s, 0) ** (gm - 1) / sg ** gm - lam * gp(u)
        return np.where(du <= 0, u, x)

    lo, hi = 0.0, 1.0
    while g(x_of(hi)).sum() < T:
        hi *= 2
        if hi > 1e30:
            return _result(inst, s, INF, threshold=m)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if g(x_of(mid)).sum() < T else (lo, mid)
    x = x_of(hi)
    return _result(inst, x, inst.cost_vec(x), threshold=m)


# ----------------------------------------------------------------- quantile / order stat
def solve_quantile(inst, k):
    """t needs x_j > m on at least k tasks (k-th largest rule). Greedy is exact: every lifted task is
    lifted to the same threshold m (just above), take the k cheapest."""
    n = inst.n
    m = inst.threshold(("q", k))
    c = np.where(inst.s > m, 0.0, np.where(inst.u > m, inst.cost_task_vec(m) if False else _cost_to(inst, m), INF))
    order = np.argsort(c)
    pick = order[:k]
    cost = c[pick].sum()
    x = inst.s.copy()
    for j in pick:
        if inst.s[j] <= m:
            x[j] = m
    lift = np.zeros(n, bool)
    lift[[j for j in pick if inst.s[j] <= m]] = True      # tied-at-threshold tasks still need the eta slack
    return _result(inst, x, cost, threshold=m, tasks=[int(j) for j in pick if inst.s[j] <= m], lift=lift)


def _cost_to(inst, m):
    d = np.maximum(phi(np.full(inst.n, m), inst.space) - inst.ph_s, 0.0)
    return (d / inst.sigma) ** inst.gamma


# --------------------------------------------- general separable (grid DP), any space/p
def solve_separable_dp(inst, rule_p, G=240, K=6000, bmax=None, rule=None):
    """Max sum_j g(x_j) s.t. cost <= B for all budgets by DP (cost rounded up -> feasible upper bound on
    I*, and rounded down -> lower bound on the grid problem). Works for logit space and p>1 (nonconvex).
    Returns dict with cost (upper), cost_lo, x."""
    n, s, u = inst.n, inst.s, inst.u
    p = rule_p
    if rule is not None and rule[0] == "wm":          # weighted mean (official aggregate), any cost space
        w = np.asarray(rule[1], float)
        g = lambda X: X * (w[:, None] if np.ndim(X) == 2 else w)
        T = inst.threshold(rule)
    elif p > 1:
        g = lambda x: x ** p
        T = n * inst.threshold(("pm", p)) ** p
    else:
        g, _, Tf = _ginfo(p)
        T = Tf(inst.threshold(("pm", p)), n)
    if g(s).sum() >= T:
        return _result(inst, s, 0.0, cost_lo=0.0)
    if g(u).sum() < T:
        return _result(inst, s, INF, cost_lo=INF)
    # grid of x per task: dense near s, include u
    grid = []
    for j in range(n):
        z = np.linspace(0, 1, G) ** 1.5
        grid.append(s[j] + z * (u[j] - s[j]))
    grid = np.array(grid)                                  # n x G
    cost = np.stack([inst.cost_task(j, grid[j]) for j in range(n)])   # n x G
    val = g(grid)
    if bmax is None:
        # budget bound: cost of lifting every task proportionally to reach T (bisection on fraction)
        lo, hi = 0.0, 1.0
        for _ in range(60):
            f = 0.5 * (lo + hi)
            xx = s + f * (u - s)
            lo, hi = (f, hi) if g(xx).sum() < T else (lo, f)
        bmax = 1.3 * inst.cost_vec(s + hi * (u - s)) + 1e-9
    out = {}
    for mode in ("up", "down"):
        step = bmax / K
        ci = np.ceil(cost / step - 1e-9).astype(int) if mode == "up" else np.floor(cost / step + 1e-9).astype(int)
        dp = np.full(K + 1, -np.inf)
        dp[0] = 0.0
        ch = np.zeros((n, K + 1), dtype=np.int16)
        for j in range(n):
            new = np.full(K + 1, -np.inf)
            arg = np.zeros(K + 1, dtype=np.int16)
            for gi in range(G):
                c = ci[j, gi]
                if c > K:
                    break
                cand = np.full(K + 1, -np.inf)
                cand[c:] = dp[: K + 1 - c] + val[j, gi]
                better = cand > new
                new = np.where(better, cand, new)
                arg = np.where(better, gi, arg)
            dp, ch[j] = new, arg
        best = np.maximum.accumulate(dp)
        kk = int(np.argmax(best >= T - 1e-12)) if (best >= T - 1e-12).any() else None
        if kk is None:
            out[mode] = (INF, None)
            continue
        # backtrack
        # recompute with explicit dp tables is memory heavy; reconstruct via stored argmax at budget kk
        # (budget index must be exact: use the first k at which dp[k] >= T)
        kk = int(np.argmax(dp >= T - 1e-12)) if (dp >= T - 1e-12).any() else kk
        xs = np.empty(n)
        k = kk
        for j in range(n - 1, -1, -1):
            gi = ch[j, k]
            xs[j] = grid[j, gi]
            k -= ci[j, gi]
        out[mode] = (kk * step, xs)
    up_cost, xs = out["up"]
    lo_cost = out["down"][0]
    res = _result(inst, xs if xs is not None else s, inst.cost_vec(xs) if xs is not None else INF, cost_lo=lo_cost,
                  grid_step=bmax / K)
    return res


# ---------------------------------------------------------------------------- dispatch
def solve(inst, rule):
    kind = rule[0]
    if kind == "q":
        return solve_quantile(inst, rule[1])
    if kind == "wm":
        return solve_mean(inst, np.asarray(rule[1], float))
    if kind == "pm":
        p = rule[1]
        if p == 1:
            return solve_mean(inst)
        if np.isneginf(p):
            return solve_quantile(inst, inst.n)
        if inst.space == "score" and p <= 1:
            return solve_pm_convex(inst, p)
        return solve_lagrangian(inst, rule)
    raise ValueError(rule)


# ------------------------------------------------------------------------------ verify
ETA = 1e-7


def verify(inst, rule, res, eta=ETA):
    """Re-rank over all M models with the (eta-slackened) solution. Returns (ok, rank)."""
    if not res["feasible"]:
        return True, None
    S2 = inst.S.copy()
    x = res["x"].copy()
    lifted = (x > inst.s + 1e-15) | res.get("lift", False)
    x = np.where(lifted, np.minimum(x + eta, 1.0 + 1e-6), x)
    S2[inst.t] = x
    if np.any(x > inst.u + eta * 1.0000001):
        return False, None
    rk = R.rank_of(R.aggregate(S2, rule), inst.t)
    return rk <= inst.r, rk


# ------------------------------------------- Lagrangian hull solver with dual bound (any space)
def solve_lagrangian(inst, rule, G=3000):
    """Separable problem min sum_j c_j(x_j) s.t. sum_j v_j(x_j) >= T, x_j on a fine per-task grid.
    Dual (Lagrangian) value is a valid lower bound for the grid problem; the primal is the hull solution on the
    feasible side of the multiplier. Returns cost (upper bound), cost_lo (dual lower bound) and the relative gap.
    Exact (gap ~ grid resolution) whenever the problem is convex; otherwise the gap is reported."""
    n, s, u = inst.n, inst.s, inst.u
    if rule[0] == "wm":
        w = np.asarray(rule[1], float)
        vfun = lambda X: X * w[:, None]
        T = inst.threshold(rule)
    else:
        p = rule[1]
        if p > 0:
            gf = lambda X: X ** p
            T = n * inst.threshold(rule) ** p
        elif p == 0:
            gf = lambda X: np.log(np.maximum(X, R.EPS_G))
            T = n * np.log(max(inst.threshold(rule), R.EPS_G))
        else:
            gf = lambda X: -(np.maximum(X, R.EPS_G) ** p)
            T = -n * max(inst.threshold(rule), R.EPS_G) ** p
        vfun = gf
    z = np.linspace(0, 1, G) ** 2
    X = s[:, None] + z[None, :] * (u - s)[:, None]               # n x G
    Cst = np.stack([inst.cost_task(j, X[j]) for j in range(n)])
    Vv = vfun(X)
    if Vv[:, 0].sum() >= T:
        return _result(inst, s, 0.0, cost_lo=0.0, gap=0.0)
    if Vv[:, -1].sum() < T:
        return _result(inst, s, INF, cost_lo=INF, gap=np.nan)

    def pick(lam):
        k = np.argmin(Cst - lam * Vv, axis=1)
        return k, Vv[np.arange(n), k].sum()

    lo, hi = 0.0, 1.0
    while pick(hi)[1] < T:
        hi *= 2
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if pick(mid)[1] < T else (lo, mid)
    k, val = pick(hi)
    x = X[np.arange(n), k]
    cost = float(Cst[np.arange(n), k].sum())
    kl = np.argmin(Cst - hi * Vv, axis=1)
    dual = float((Cst - hi * Vv)[np.arange(n), kl].sum() + hi * T)
    return _result(inst, x, cost, cost_lo=dual, gap=(cost - dual) / max(dual, 1e-12))
