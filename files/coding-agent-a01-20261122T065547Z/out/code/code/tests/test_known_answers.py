"""Known-answer and brute-force tests for lbgame.core.  Run: python -I tests/test_known_answers.py"""
import sys, os, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from lbgame.core import *

rng = np.random.default_rng(12345)
out = {}

# ---- 1. closed-form hand examples -------------------------------------------------------
S = np.array([[90., 90., 90.], [80., 80., 80.], [60., 60., 100.]])   # leader 0 under mean/median/borda
B = Board(S)
r = solve(B, 1, "mean", 100, "cost")
assert abs(r["value"] - 3 * (90 - 80) - 3 * EPS) < 1e-9 or abs(r["value"] - 30) < 1e-4, r      # mean gap 10 => 30 points total
r = solve(B, 1, "median", 100, "count")
assert r["value"] == 2.0, r                       # need two tasks above 90 (median of 3)
r = solve(B, 1, "median", 100, "cost")
assert abs(r["value"] - 20) < 1e-4, r             # two tasks lifted by 10
r = solve(B, 2, "plurality", 100, "count", g=None)
assert r["value"] == 1.0 or r["first0"], r        # model 2 already wins 1 task; model 0 wins 2
print("hand examples ok")

# ---- 2. cardinal closed forms vs exhaustive grid ----------------------------------------
def rand_board(n, m, hi, ties=True):
    return Board(rng.integers(0, hi, size=(n, m)).astype(float))

n_checked = 0
worst = {}
for rule in CARDINAL:
    for trial in range(120):
        m = int(rng.choice([3, 4, 5]))
        n = int(rng.integers(3, 6))
        B = rand_board(n, m, 9)
        cap = 10.0
        t = int(rng.integers(0, n))
        for mode, g in [("cost", None), ("count", None), ("count", 2.0), ("count", 4.0)]:
            r = solve_cardinal(B, t, rule, cap, mode, g)
            grid = np.arange(0, 11.0)
            b = brute(B, t, rule, cap, mode, g if mode == "count" else None, grid=grid)
            v = r["value"]
            if r["first0"]:
                assert b == 0, (rule, B.S, t, r, b)
            elif v == INF:
                assert b == INF, (rule, mode, g, B.S, t, r, b)
            else:
                assert verify_plan(B, t, rule, r["plan"]) or mode == "cost" and False, (rule, mode, B.S, t, r)
                if mode == "count":
                    assert abs(v - b) < 1e-9, (rule, mode, g, B.S, t, r, b)
                else:
                    assert b >= v - 1e-5 and b <= v + m + 1e-5, (rule, mode, B.S, t, r, b)
                    worst[rule] = max(worst.get(rule, 0), b - v)
            n_checked += 1
print("cardinal vs brute: %d checks ok; max (grid - closed form) per rule:" % n_checked, {k: round(v, 3) for k, v in worst.items()})
out["cardinal_checks"] = n_checked


# ---- 2b. exact equality for order-statistic rules when strictness step = grid step ----------
import lbgame.core as core
n_exact = 0
for rule in ["median", "min", "q25", "q75", "max"]:
    for trial in range(150):
        m = int(rng.choice([3, 4, 5]))
        if rule == "median":
            m = int(rng.choice([3, 5]))
        n = int(rng.integers(3, 6))
        B = rand_board(n, m, 9)
        t = int(rng.integers(0, n))
        for mode, g in [("cost", None), ("cost2", None), ("count", None), ("count", 3.0)]:
            core.EPS = 1.0
            r = solve_cardinal(B, t, rule, 10.0, mode, g)
            core.EPS = 1e-6
            b = brute(B, t, rule, 10.0, mode, g if mode == "count" else None, grid=np.arange(0, 11.0))
            if r["first0"]:
                assert b == 0
            else:
                assert (r["value"] == INF and b == INF) or abs(r["value"] - b) < 1e-9, (rule, mode, g, B.S.tolist(), t, r, b)
            n_exact += 1
print("order-statistic exact-equality checks ok:", n_exact)
out["orderstat_exact_checks"] = n_exact

# ---- 2c. even-m median (mean of two middle values), half-integer grid, EPS = grid step -------
n_even = 0
for trial in range(15):
    n = int(rng.integers(3, 6))
    B = Board(rng.integers(0, 6, size=(n, 4)).astype(float))
    t = int(rng.integers(0, n))
    for mode in ["cost"]:
        core.EPS = 0.25   # sum of the two middle values moves in steps of 0.5
        r = solve_cardinal(B, t, "median", 6.0, "cost", None)
        core.EPS = 1e-6
        b = brute(B, t, "median", 6.0, "cost", None, grid=np.arange(0, 6.5, 0.5))
        if r["first0"]:
            assert b == 0
        else:
            # continuous optimum may sit between grid points (x = z = L + EPS): grid value is within one grid step
            assert (r["value"] == INF and b == INF) or (-1e-9 <= b - r["value"] <= 0.5 + 1e-9), (B.S.tolist(), t, r, b)
        n_even += 1
    # count mode on integer grid, EPS=0.5 (strictness step of the average is 0.5)
    for g in [None, 2.0]:
        core.EPS = 0.5
        r = solve_cardinal(B, t, "median", 6.0, "count", g)
        core.EPS = 1e-6
        b = brute(B, t, "median", 6.0, "count", g, grid=np.arange(0, 7.0))
        if not r["first0"]:
            assert (r["value"] == INF and b == INF) or abs(r["value"] - b) < 1e-9, (B.S.tolist(), t, g, r, b)
        n_even += 1
print("even-median exact checks ok:", n_even)
out["even_median_checks"] = n_even

# ---- 3. ordinal MILP vs exhaustive ----------------------------------------------------
n_checked = 0
t0 = time.time()
for rule in ORDINAL:
    for trial in range(150):
        m = int(rng.choice([3, 4]))
        n = int(rng.integers(4, 7))
        B = rand_board(n, m, 8)
        cap = 12.0
        t = int(rng.integers(0, n))
        for mode, g in [("cost", None), ("cost2", None), ("count", None), ("count", 2.0), ("count", 5.0), ("count", rng.integers(0, 6, size=m).astype(float))]:
            r = solve_ordinal(B, t, rule, cap, mode, g, init_rivals=int(rng.choice([1, 2, 25])))   # exercises lazy rival generation
            b = brute(B, t, rule, cap, mode, g)
            v = r["value"]
            if r["first0"]:
                assert b == 0, (rule, B.S, t, r, b)
            else:
                assert (v == INF and b == INF) or abs(v - b) < 1e-4, (rule, mode, g, B.S.tolist(), t, r, b)
                if v < INF:
                    assert verify_plan(B, t, rule, r["plan"])
            n_checked += 1
print("ordinal MILP vs brute: %d checks ok (%.1fs)" % (n_checked, time.time() - t0))
out["ordinal_checks"] = n_checked

# ---- 3b. copeland fast path == direct recomputation ----------------------------------------
for trial in range(200):
    B = rand_board(int(rng.integers(4, 9)), int(rng.integers(2, 6)), 6)
    t = int(rng.integers(0, B.n)); row = rng.integers(0, 9, size=B.m).astype(float)
    S2 = B.S.copy(); S2[t] = row
    for rule in ALL_RULES:
        a1 = agg_with_row(B, t, row, rule); a2 = agg_scores(S2, rule, B.zw)
        assert np.allclose(a1, a2), (rule, a1, a2)
print("agg_with_row consistency ok")


# ---- 3c. thinned candidate levels give an upper bound that is still a valid plan --------------------
for trial in range(60):
    B = rand_board(int(rng.integers(8, 14)), 4, 30)
    t = int(rng.integers(0, B.n))
    for rule in ORDINAL:
        ex = solve_ordinal(B, t, rule, 40.0, "cost", None)
        th = solve_ordinal(B, t, rule, 40.0, "cost", None, max_levels=3)
        if not ex["first0"]:
            assert th["value"] >= ex["value"] - 1e-4, (rule, ex, th)
            if th["value"] < INF:
                assert verify_plan(B, t, rule, th["plan"])
print("thinned-level upper bounds ok")

# ---- 3d. independent LP check of mean / zmean cost on a random continuous board --------------------
from scipy.optimize import linprog
for trial in range(100):
    B = Board(rng.uniform(0, 100, size=(12, 7)))
    t = int(rng.integers(0, 12))
    for rule in ["mean", "zmean"]:
        r = solve_cardinal(B, t, rule, 100.0, "cost", None)
        if r["first0"]:
            continue
        w = (B.zw / B.zw.sum()) if rule == "zmean" else np.full(7, 1 / 7)
        a = agg_scores(B.S, rule, B.zw); L = np.max(np.delete(a, t))
        res = linprog(np.ones(7), A_ub=[-w], b_ub=[-(L + EPS - w @ B.S[t])], bounds=[(0, 100 - B.S[t, j]) for j in range(7)])
        assert (res.status == 2 and r["value"] == INF) or abs(res.fun - r["value"]) < 1e-6, (rule, res.fun, r["value"])
print("LP cross-check of mean/zmean ok")

# ---- 3e. quadratic-effort (cost2): mean/zmean vs SLSQP; even median vs fine grid -----------------
from scipy.optimize import minimize
for trial in range(60):
    B = Board(rng.uniform(0, 100, size=(10, 6)))
    t = int(rng.integers(0, 10))
    for rule in ["mean", "zmean"]:
        r = solve_cardinal(B, t, rule, 100.0, "cost2", None)
        if r["first0"]:
            continue
        w = (B.zw / B.zw.sum()) if rule == "zmean" else np.full(6, 1 / 6)
        a = agg_scores(B.S, rule, B.zw); L = np.max(np.delete(a, t))
        h = 100 - B.S[t]
        res = minimize(lambda d: np.sum(d ** 2), x0=np.minimum(h, 1.0), jac=lambda d: 2 * d, bounds=[(0, hh) for hh in h],
                       constraints=[dict(type="ineq", fun=lambda d: w @ d - (L + EPS - w @ B.S[t]), jac=lambda d: w)], method="SLSQP",
                       options=dict(ftol=1e-12, maxiter=500))
        assert abs(res.fun - r["value"]) < 1e-4 * max(1.0, r["value"]), (rule, res.fun, r["value"])
        assert verify_plan(B, t, rule, r["plan"])
for trial in range(20):
    B = Board(rng.uniform(0, 100, size=(6, 4)))
    t = int(rng.integers(0, 6))
    r = solve_cardinal(B, t, "median", 100.0, "cost2", None)
    if r["first0"]:
        continue
    assert verify_plan(B, t, "median", r["plan"]), r
    # no random feasible point beats it
    a = agg_scores(B.S, "median"); L = np.max(np.delete(a, t)); best = INF
    for _ in range(20000):
        d = rng.uniform(0, 1, 4) * (100 - B.S[t]) * rng.choice([0.05, 0.2, 1.0])
        row = B.S[t] + d
        if np.median(row) > L:
            best = min(best, np.sum(d ** 2))
    assert best >= r["value"] - 1e-6, (best, r["value"])
print("cost2 cross-checks ok")

# ---- 4. null test: random scores => every rule should be roughly equally hard ----------
# (invariants) monotonicity: a plan found for g must remain valid if gains were larger -> k(g) nonincreasing
for rule in ALL_RULES:
    for trial in range(30):
        B = rand_board(7, 5, 50)
        t = int(rng.integers(0, 7))
        ks = [solve(B, t, rule, 100.0, "count", g)["value"] for g in [1.0, 5.0, 20.0, None]]
        assert all(ks[i] >= ks[i + 1] for i in range(3)), (rule, ks)
print("monotonicity in g ok")
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "results", "test_known_answers.json"), "w"))
print("ALL TESTS PASSED")
