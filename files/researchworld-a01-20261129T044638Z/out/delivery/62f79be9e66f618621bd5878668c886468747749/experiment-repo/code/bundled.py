"""Bundled plans: the developer cannot target single sub-tasks; every sub-task of a benchmark (group) is lifted by one common amount lam_g
(s'_j = min(1, s_j + lam_g)).  The rule is applied to the sub-task board.  Plan cost:
  K      number of benchmarks (groups) lifted, each by at most bcap
  depth  sum_g |g| lam_g   (score units; the same number of points per sub-task in a group, ceiling savings are not netted)
Exact for the linear rule (LP), quantile rules (DP over groups) and rank rules (MILP in invest._rank_model)."""
import math
import numpy as np
from scipy.optimize import linprog
import invest as iv

INF = math.inf; EPS = iv.EPS; TOL = iv.TOL

def bundled(S, t, rule, w, groups, bcap, objective, time_limit=120):
    """returns (value, status); bcap in score units (0.05 = 5 points)."""
    s, R = iv._mk(S, t); m = len(s); groups = np.asarray(groups)
    u = iv._ceil(np.minimum(1.0, s + bcap), s); bcap = bcap + EPS      # same EPS slack as invest(): a lift exactly to a rival's score passes it
    if iv.is_first(S, t, rule, w): return 0.0, "opt"
    G = list(dict.fromkeys(groups.tolist()))
    if rule[0] in ("borda", "plural", "copeland"):
        return iv.invest_rank(S, t, u, rule, objective, time_limit, groups=groups, bcap=bcap)
    if rule == ("pm", 1):
        wn = (np.ones(m) if w is None else np.asarray(w, float)); wn = wn / wn.sum()
        gap = iv._pm_target(R, 1, wn) - wn.dot(s) + TOL
        h = u - s
        if objective == "K":
            gains = sorted([float((wn[groups == g] * h[groups == g]).sum()) for g in G], reverse=True)
            c = np.cumsum(gains); k = np.flatnonzero(c >= gap)
            return (float(k[0] + 1), "opt") if len(k) else (INF, "opt")
        # LP: min sum_g |g| lam_g  s.t.  sum_j w_j c_j >= gap,  c_j <= lam_g(j),  c_j <= h_j,  0 <= lam_g <= bcap
        ng = len(G); gi = np.array([G.index(x) for x in groups])
        cost = np.r_[np.zeros(m), [float((groups == g).sum()) for g in G]]
        A = np.zeros((m + 1, m + ng)); b = np.zeros(m + 1)
        for j in range(m): A[j, j] = 1; A[j, m + gi[j]] = -1
        A[m, :m] = -wn; b[m] = -gap
        res = linprog(cost, A_ub=A, b_ub=b, bounds=[(0, h[j]) for j in range(m)] + [(0, bcap)] * ng, method="highs")
        return (float(res.fun), "opt") if res.status == 0 else (INF, "opt")
    if rule[0] == "q":
        o = rule[1]; r = m - o + 1; Astar = iv.q_value(R, o).max()
        above = s > Astar + TOL; c0 = int(above.sum())
        if c0 >= r: return 0.0, "opt"
        need = r - c0
        # per group: tasks (not yet above) that can pass at lam <= bcap, sorted by required lift
        opts = []
        for g in G:
            idx = np.flatnonzero((groups == g) & ~above & (u >= Astar - TOL))
            d = np.sort(Astar + EPS - s[idx])
            opts.append(d)
        if sum(len(d) for d in opts) < need: return INF, "opt"
        if objective == "K":
            cnt = sorted([len(d) for d in opts], reverse=True); c = np.cumsum(cnt)
            return float(np.flatnonzero(c >= need)[0] + 1), "opt"
        # DP over groups: dp[q] = min cost to pass q tasks, group cost |g| * d_(q_g) (the q_g-th smallest lift)
        sizes = [int((groups == g).sum()) for g in G]
        dp = np.full(need + 1, INF); dp[0] = 0.0
        for d, sz in zip(opts, sizes):
            nd = dp.copy()
            for q in range(1, len(d) + 1):
                cst = sz * d[q - 1]
                for have in range(need + 1):
                    if dp[have] < INF:
                        tgt = min(need, have + q)
                        if dp[have] + cst < nd[tgt]: nd[tgt] = dp[have] + cst
            dp = nd
        return (float(dp[need]), "opt") if dp[need] < INF else (INF, "opt")
    raise NotImplementedError(rule)
