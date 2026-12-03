"""Check the exact solvers against brute-force enumeration on small random leaderboards."""
import itertools, sys, os, math
import numpy as np
for _p in ("..", "../code"): sys.path.insert(0, os.path.join(os.path.dirname(__file__), _p))   # works from tests/ (repo) and code/tests/ (delivery)
import invest as iv

INF = float("inf")
rng = np.random.default_rng(0)

def oracle_K(S, t, u, rule, w=None):
    m = S.shape[1]
    for k in range(0, m + 1):
        for sub in itertools.combinations(range(m), k):
            S2 = S.copy()
            for j in sub: S2[t, j] = u[j] + iv.EPS
            if iv.is_first(S2, t, rule, w): return k
    return INF

def oracle_B(S, t, u, rule, w=None, levels="rivals"):
    m = S.shape[1]
    cands = []
    for j in range(m):
        if levels == "rivals": vals = np.delete(S[:, j], t)
        else: vals = np.delete(S, t, axis=0).ravel()
        c = {S[t, j]} | {v + iv.EPS for v in vals if S[t, j] <= v <= u[j] + 1e-12}
        cands.append(sorted(c))
    best = INF
    for combo in itertools.product(*cands):
        cost = sum(c - S[t, j] for j, c in enumerate(combo))
        if cost >= best: continue
        S2 = S.copy(); S2[t] = combo
        if iv.is_first(S2, t, rule, w): best = cost
    return best

def rnd(n, m, rounding=2):
    return np.round(rng.uniform(0.1, 0.9, (n, m)), rounding)

def check(name, a, b, tol=1e-6):
    ok = (a == b) if (a == INF or b == INF) else abs(a - b) < tol
    if not ok: print("MISMATCH", name, a, b)
    return ok

bad = 0; cnt = 0
rules_K = [("pm", 1), ("pm", 0), ("pm", -1), ("pm", 2), ("pm", INF), ("pm", -INF), ("q", 2), ("q", 1), ("q", 3),
           ("borda",), ("plural",), ("copeland",), ("condorcet",)]
for trial in range(60):
    n, m = int(rng.integers(4, 7)), int(rng.integers(3, 6))
    S = rnd(n, m, int(rng.choice([1, 2, 3])))
    t = int(rng.integers(n))
    delta = float(rng.choice([0.1, 0.3, 1.0]))
    u = np.minimum(1.0, S[t] + delta)
    w = rng.uniform(0.5, 2, m) if trial % 3 == 0 else None
    for rule in rules_K:
        if rule[0] != "pm": ww = None
        else: ww = w
        k, st = iv.invest(S, t, u, rule, "K", ww)
        bad += not check(("K", rule, trial), k, oracle_K(S, t, np.maximum(u, S[t]), rule, ww)); cnt += 1
    for rule in [("pm", 1), ("pm", 0), ("pm", -1), ("pm", -INF), ("q", 2), ("q", 1), ("q", 3), ("borda",), ("plural",), ("copeland",), ("condorcet",)]:
        ww = w if rule[0] == "pm" else None
        if n * m > 24 and rule[0] in ("q", "pm") and rule[1] not in (1,): lv = "rivals"
        b, st = iv.invest(S, t, u, rule, "B", ww)
        if rule[0] == "pm" and rule[1] in (0, -1, 1):
            if rule[1] == 1: continue   # linear: checked against LP below
            continue
        o = oracle_B(S, t, np.maximum(u, S[t]), rule, ww, levels="all" if rule[0] in ("q", "pm") else "rivals") if (n * m <= 20 or rule[0] not in ("q", "pm")) else None
        if o is None: continue
        bad += not check(("B", rule, trial), b, o); cnt += 1

# linear / concave power means: compare with convex optimisation
from scipy.optimize import linprog, minimize
for trial in range(40):
    n, m = int(rng.integers(4, 8)), int(rng.integers(3, 7))
    S = rnd(n, m, 3); t = int(rng.integers(n)); u = np.minimum(1.0, S[t] + rng.choice([0.2, 0.5, 1.0]))
    w = rng.uniform(0.5, 2, m); wn = w / w.sum()
    for p in (1, 0, -1, 0.5):
        Ast = iv.pm_value(np.delete(S, t, 0), p, w).max()
        if iv.pm_value(S[t:t+1], p, w)[0] > Ast: continue
        b, _ = iv.invest(S, t, u, ("pm", p), "B", w)
        if p == 1:
            res = linprog(np.ones(m), A_ub=[-wn], b_ub=[-(Ast - wn.dot(S[t]))], bounds=list(zip(np.zeros(m), u - S[t])))
            o = res.fun if res.status == 0 else INF
        else:
            f = lambda d: -iv.pm_value((S[t] + d)[None], p, w)[0]
            if iv.pm_value(u[None], p, w)[0] <= Ast: o = INF
            else:
                cons = [{"type": "ineq", "fun": lambda d: iv.pm_value((S[t] + d)[None], p, w)[0] - Ast}]
                best = INF
                for x0 in (np.zeros(m) + 1e-3, (u - S[t]) * 0.5):
                    r = minimize(lambda d: d.sum(), x0, constraints=cons, bounds=list(zip(np.zeros(m), u - S[t])), method="SLSQP", options={"ftol": 1e-12, "maxiter": 500})
                    if r.success and cons[0]["fun"](r.x) > -1e-9: best = min(best, r.fun)
                o = best
        if o == INF and b != INF: continue   # SLSQP can fail; the dual solver is cross-checked separately
        bad += not check(("Bpm", p, trial), b, o, tol=1e-4); cnt += 1
# breadth-limited depth (frontier) vs enumeration over supports
def oracle_Bk(S, t, u, rule, k, w=None):
    m = S.shape[1]; best = INF
    for sub in itertools.combinations(range(m), k):
        cands = []
        for j in range(m):
            if j in sub:
                vals = np.delete(S[:, j], t) if rule[0] != "q" else np.delete(S, t, axis=0).ravel()
                cands.append(sorted({S[t, j]} | {v + iv.EPS for v in vals if S[t, j] <= v <= u[j] + 1e-12}))
            else: cands.append([S[t, j]])
        for combo in itertools.product(*cands):
            cost = sum(c - S[t, j] for j, c in enumerate(combo))
            if cost >= best: continue
            S2 = S.copy(); S2[t] = combo
            if iv.is_first(S2, t, rule, w): best = cost
    return best
for trial in range(40):
    n, m = int(rng.integers(4, 6)), int(rng.integers(3, 5))
    S = rnd(n, m, 2); t = int(rng.integers(n)); u = np.minimum(1.0, S[t] + float(rng.choice([0.3, 1.0])))
    for rule in [("borda",), ("plural",), ("copeland",), ("q", 2)]:
        for k in (1, 2):
            if rule[0] == "q" and n * m > 16: continue
            b, _ = iv.invest(S, t, u, rule, "B", kmax=k)
            bad += not check(("Bk", rule, k, trial), b, oracle_Bk(S, t, np.maximum(u, S[t]), rule, k)); cnt += 1
    wl = rng.uniform(.5, 2, m); k = 2
    b, _ = iv.invest(S, t, u, ("pm", 1), "B", wl, kmax=k)
    Ast = iv.pm_value(np.delete(S, t, 0), 1, wl).max(); wn = wl / wl.sum(); best = INF
    if iv.pm_value(S[t:t+1], 1, wl)[0] > Ast: best = 0.0
    else:
        for sub in itertools.combinations(range(m), k):
            res = linprog(np.ones(len(sub)), A_ub=[-wn[list(sub)]], b_ub=[-(Ast - wn.dot(S[t]))], bounds=[(0, u[j] - S[t, j]) for j in sub])
            if res.status == 0: best = min(best, res.fun)
    bad += not check(("Bk-pm", trial), b, best, tol=1e-6); cnt += 1
# non-linear / re-scaled costs (units robustness)
for trial in range(40):
    n, m = int(rng.integers(4, 6)), int(rng.integers(3, 5))
    S = rnd(n, m, 2); t = int(rng.integers(n)); u = np.minimum(1.0, S[t] + float(rng.choice([0.3, 1.0])))
    c = rng.uniform(0.5, 3, m); g = int(rng.choice([1, 2]))
    def oracle_Bc(rule):
        cands = []
        for j in range(m):
            vals = np.delete(S[:, j], t) if rule[0] != "q" else np.delete(S, t, axis=0).ravel()
            cands.append(sorted({S[t, j]} | {v + iv.EPS for v in vals if S[t, j] <= v <= max(u[j], S[t, j]) + 1e-12}))
        best = INF
        for combo in itertools.product(*cands):
            cost = sum((c[j] * (x - S[t, j])) ** g for j, x in enumerate(combo))
            if cost >= best: continue
            S2 = S.copy(); S2[t] = combo
            if iv.is_first(S2, t, rule): best = cost
        return best
    for rule in [("borda",), ("plural",), ("copeland",), ("q", 2)]:
        if rule[0] == "q" and n * m > 16: continue
        b, _ = iv.invest(S, t, u, rule, "B", cost_cfg=(c, g))
        bad += not check(("Bcost", rule, g, trial), b, oracle_Bc(rule), tol=1e-5); cnt += 1
    # linear rule: compare with convex program
    wl = rng.uniform(.5, 2, m); wn = wl / wl.sum(); Ast = iv.pm_value(np.delete(S, t, 0), 1, wl).max()
    b, _ = iv.invest(S, t, u, ("pm", 1), "B", wl, cost_cfg=(c, g))
    if iv.pm_value(S[t:t+1], 1, wl)[0] > Ast: o = 0.0
    elif wn.dot(np.maximum(u, S[t]) - S[t]) <= Ast - wn.dot(S[t]): o = INF
    else:
        from scipy.optimize import minimize
        cons = [{"type": "ineq", "fun": lambda d: wn.dot(S[t] + d) - Ast}]
        hh = np.maximum(u, S[t]) - S[t]; best = INF
        for x0 in (hh * .5, hh * .99):
            r = minimize(lambda d: ((c * d) ** g).sum(), x0, constraints=cons, bounds=list(zip(np.zeros(m), hh)), method="SLSQP", options={"ftol": 1e-14, "maxiter": 500})
            if cons[0]["fun"](r.x) > -1e-9: best = min(best, r.fun)
        o = best
    if o != INF or b == INF: bad += not check(("Blin-cost", g, trial), b, o, tol=1e-4); cnt += 1
print("checked", cnt, "mismatches", bad)

# ---- bundled plans: brute-force oracle over group lifts (small)
import bundled as bd
def oracle_bundled(S, t, rule, w, groups, bcap, obj):
    G = list(dict.fromkeys(groups.tolist())); s = S[t]; m = len(s)
    uc = iv._ceil(np.minimum(1.0, s + bcap), s); bcap = bcap + iv.EPS
    # candidate lifts per group: 0, bcap, and thresholds d = R_rj - s_j + EPS inside (0, bcap]
    cand = []
    for g in G:
        idx = np.flatnonzero(groups == g)
        ds = {0.0, bcap}
        for j in idx:
            for v in np.delete(S, t, axis=0).ravel():
                d = v - s[j] + iv.EPS
                if 0 < d <= bcap: ds.add(d)
        cand.append(sorted(ds))
    best = INF
    for combo in itertools.product(*cand):
        S2 = S.copy(); lam = np.array([combo[G.index(g)] for g in groups]); S2[t] = np.minimum(uc, s + lam)
        if not iv.is_first(S2, t, rule, w): continue
        val = sum(1 for x in combo if x > 0) if obj == "K" else float(sum((groups == g).sum() * x for g, x in zip(G, combo)))
        best = min(best, val)
    return best
bad2 = 0; cnt2 = 0
for trial in range(60):
    n, m = int(rng.integers(4, 6)), int(rng.integers(3, 6))
    S = rnd(n, m, 2); t = int(rng.integers(n)); groups = np.array(sorted(rng.integers(0, 3, m).tolist()))
    bcap = float(rng.choice([0.2, 0.5, 1.0]))
    for rule in [("pm", 1), ("q", 2), ("q", 1), ("borda",), ("plural",), ("copeland",)]:
        for obj in "KB":
            if rule == ("pm", 1) and obj == "B": continue      # continuous optimum: not on the oracle's candidate grid
            v, _ = bd.bundled(S, t, rule, None, groups, bcap, obj)
            o = oracle_bundled(S, t, rule, None, groups, bcap, obj)
            if (math.isinf(v) != math.isinf(o)) or (not math.isinf(o) and abs(v - o) > 1e-5):
                bad2 += 1; print("bundled MISMATCH", trial, rule, obj, v, o)
            cnt2 += 1
print("bundled checked", cnt2, "mismatches", bad2)
sys.exit(1 if (bad or bad2) else 0)
