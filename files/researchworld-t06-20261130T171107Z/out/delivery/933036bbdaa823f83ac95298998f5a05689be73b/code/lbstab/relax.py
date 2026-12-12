"""LP-relaxation lower estimate of the minimum k* (the 'bracket' below the greedy / local-search upper bound).

If the perturbed data have MLE beta' (strictly concave penalised likelihood, so beta' is the unique MLE iff the score
equations hold), the score equations are LINEAR in the amounts a_o of the perturbation ops for a fixed beta':
    X^T( dS(a) - dN(a) sigma(X beta') ) = -g(beta'),   g = X^T(S - N sigma) - lam*beta'.
So for fixed beta' the cheapest real-valued perturbation is a linear program.  A perturbation that makes c overtake t
passes (along the segment 0 -> a) through a point with theta_c = theta_t, so
    k*_exact >= LB = min over beta' with theta_c = theta_t of LP(beta')          (real-valued relaxation).
The min over the (p-1)-dimensional surface is searched by multi-start Nelder-Mead with an elastic LP (slack on the
score equations): the result is a lower ESTIMATE; it is a certified bound only if the search found the global
minimum, which this code does not prove.  It is validated against exhaustive exact values on tiny instances."""
import numpy as np
from scipy.optimize import linprog, minimize
from scipy.special import expit
from . import bt, search

BIG = 1e3  # price of one unit of score-equation violation


def lp_value(d, counts0, ops, beta, S, N):
    sig = expit(d.X @ beta)
    g = d.X.T @ (S - N * sig) - d.lam * beta
    coef = ops.dS - ops.dN * sig[ops.cell]                          # (nops,)
    A = (d.X[ops.cell] * coef[:, None]).T                           # (p, nops)
    p, n = A.shape
    # variables: a (n), slack+ (p), slack- (p)
    Aeq = np.hstack([A, np.eye(p), -np.eye(p)])
    beq = -g
    c = np.concatenate([np.ones(n), BIG * np.ones(2 * p)])
    grp = ops.group
    gids = np.unique(grp[grp >= 0])
    if len(gids):
        pos = {g_: i for i, g_ in enumerate(gids)}
        Aub = np.zeros((len(gids), n + 2 * p))
        for o in np.where(grp >= 0)[0]:
            Aub[pos[grp[o]], o] = 1.0
        bub = np.array([ops.origin_cap[np.where(grp == g_)[0][0]] for g_ in gids])
    else:
        Aub = bub = None
    r = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=(0, None), method="highs")
    if r.status != 0:
        return 1e9, 1e9
    return float(r.fun), float(r.x[n:].sum())


def lower_estimate(d, counts0, t, c, arm, greedy_res=None, starts=12, maxiter=300, seed=0, ops=None):
    """Return (LB_real, LB_int, viol) = min LP value over beta' with theta_c = theta_t (multi-start)."""
    ops = ops or search.Ops(d, counts0, arm, c, t)
    S, N = bt.score_total(counts0)
    b0, _ = bt.fit(d, counts0)
    rng = np.random.default_rng(seed)
    p = d.p

    def lift(z):
        b = np.empty(p)
        keep = [i for i in range(p) if i != c]
        b[keep] = z
        b[c] = b[t]
        return b

    def f(z):
        return lp_value(d, counts0, ops, lift(z), S, N)[0]

    keep = [i for i in range(p) if i != c]
    starts_z = []
    ends = [b0]
    if greedy_res is not None:
        ends.append(greedy_res.beta)
    for e in ends:
        for w in (1.0, 0.7, 0.4):
            b = b0 + w * (e - b0)
            b = b.copy(); mid = 0.5 * (b[t] + b[c]); b[t] = b[c] = mid
            starts_z.append(b[keep])
    while len(starts_z) < starts:
        e = ends[-1]
        b = b0 + rng.uniform(0.3, 1.2) * (e - b0) + rng.normal(0, 0.05, p)
        b = b.copy(); mid = 0.5 * (b[t] + b[c]); b[t] = b[c] = mid
        starts_z.append(b[keep])
    best = (np.inf, None)
    for z0 in starts_z:
        r = minimize(f, z0, method="Nelder-Mead", options=dict(maxiter=maxiter, xatol=1e-4, fatol=1e-4, initial_simplex=None))
        if r.fun < best[0]:
            best = (r.fun, r.x)
    val, viol = lp_value(d, counts0, ops, lift(best[1]), S, N)
    return val, int(np.ceil(val - 1e-6)), viol
