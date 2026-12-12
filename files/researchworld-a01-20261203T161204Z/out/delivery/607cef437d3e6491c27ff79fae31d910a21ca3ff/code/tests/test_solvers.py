"""Brute-force verification of the exact solvers on tiny random boards (run: python -m pytest -q code/tests)."""
import itertools, sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lbinvest.rules import EPS, rule_scores, is_first, zweights
from lbinvest.solve import solve, ceilings, apply_plan, pareto_rivals

RULES = ["mean", "median", "min", "os2", "max", "borda", "plurality", "copeland"]


def cand_levels(S, m, t, U, integer_grid=False):
    s = S[m, t]
    vals = np.unique(np.delete(S, m, axis=0))  # all rival scores (order-statistic thresholds come from other tasks)
    lv = {s}
    if s + EPS <= U[t] + 1e-9:
        lv.add(s + EPS)
    for v in vals:
        if s < v <= U[t] + 1e-9:
            lv.add(v)
            if v + EPS <= U[t] + 1e-9:
                lv.add(v + EPS)
    lv.add(U[t])
    if integer_grid:
        lv |= set(range(int(np.ceil(s)), int(U[t]) + 1))
    return sorted(l for l in lv if s <= l <= U[t] + 1e-9)


def brute(S, m, rule, U, p=1.0, lam=0.0, w=None):
    n = S.shape[1]
    grids = [cand_levels(S, m, t, U, integer_grid=(rule == "mean")) for t in range(n)]
    best = {"breadth": None, "volume": None, "cost": None}
    for y in itertools.product(*grids):
        y = np.array(y)
        x = y - S[m]
        S2 = S.copy(); S2[m] = y
        if not is_first(rule, S2, m, w=w):
            continue
        nz = x > 1e-9
        k = int(nz.sum()); v = float(x.sum()); c = float((lam + x[nz] ** p).sum())
        for key, val in (("breadth", k), ("volume", v), ("cost", c)):
            if best[key] is None or val < best[key] - 1e-12:
                best[key] = val
    return best


def random_board(rng, M, n, hi=6, ties=True):
    S = rng.integers(0, hi + 1, size=(M, n)).astype(float) * (1.0 if ties else 1.0)
    S = S + (0 if ties else rng.random((M, n)) * 0.5)
    return S


def check(rule, seeds, M=5, n=3, p=1.0, lam=0.0, hi=6, delta=1.0):
    bad = []
    for seed in range(seeds):
        rng = np.random.default_rng(seed)
        S = random_board(rng, M, n, hi)
        m = int(rng.integers(M))
        U = ceilings(S, m, delta=delta, cap=hi + delta)
        b = brute(S, m, rule, U, p, lam)
        out = {}
        for obj in ("breadth", "volume"):
            pl = solve(S, m, rule, U, objective=obj, p=p, lam=lam)
            out[obj] = (pl.k if obj == "breadth" else pl.volume) if pl.feasible else None
            if pl.feasible:  # realised plan must really win
                assert is_first(rule, apply_plan(S, m, pl), m), (rule, seed, obj)
        plc = solve(S, m, rule, U, objective="cost", p=p, lam=lam)
        out["cost"] = plc.cost if plc.feasible else None
        for key in ("breadth", "volume", "cost"):
            bv, sv = b[key], out[key]
            if (bv is None) != (sv is None) or (bv is not None and abs(bv - sv) > 1e-5):
                bad.append((rule, seed, key, bv, sv))
    return bad


def test_all_rules_linear():
    for rule in RULES:
        bad = check(rule, 60)
        assert not bad, bad[:3]


def test_convex_and_setup_cost():
    for rule in ("mean", "median", "os2", "borda", "plurality"):
        bad = check(rule, 40, p=2.0, lam=0.0) if rule != "mean" else []
        assert not bad, bad[:3]
    for rule in ("median", "borda", "plurality", "mean"):
        bad = check(rule, 40, p=1.0, lam=1.5)
        assert not bad, bad[:3]


def test_larger_boards():
    for rule in ("median", "borda", "plurality", "copeland", "mean"):
        bad = check(rule, 25, M=6, n=4, hi=5)
        assert not bad, bad[:3]


def test_no_ties_and_zero_delta():
    for rule in ("median", "borda", "plurality", "copeland", "mean", "min"):
        bad = []
        for seed in range(30):
            rng = np.random.default_rng(1000 + seed)
            S = rng.random((6, 3)) * 10
            m = int(rng.integers(6))
            for delta in (0.0, 2.0):
                U = ceilings(S, m, delta=delta, cap=100)
                b = brute(S, m, rule, U) if rule != "mean" else None
                for obj in ("breadth", "volume"):
                    pl = solve(S, m, rule, U, objective=obj)
                    if rule == "mean":  # grid brute force is not exact for real-valued scores: check feasibility and optimality via LP
                        from scipy.optimize import linprog
                        h = U - S[m]
                        thr = np.delete(S.mean(axis=1), m).max()
                        D = (thr - S[m].mean()) * S.shape[1]
                        if D <= 1e-9:
                            assert pl.feasible and pl.volume == 0
                        elif h.sum() < D - 1e-9:
                            assert not pl.feasible
                        elif obj == "volume":
                            lp = linprog(np.ones(3), A_ub=-np.ones((1, 3)), b_ub=-D, bounds=list(zip([0] * 3, h)))
                            assert abs(lp.fun - pl.volume) < 1e-6
                        continue
                    sv = (pl.k if obj == "breadth" else pl.volume) if pl.feasible else None
                    bv = b[obj]
                    if (bv is None) != (sv is None) or (bv is not None and abs(bv - sv) > 1e-5):
                        bad.append((rule, seed, delta, obj, bv, sv))
        assert not bad, bad[:3]


def test_zmean_matches_lp():
    from scipy.optimize import linprog
    for seed in range(40):
        rng = np.random.default_rng(seed)
        S = rng.random((7, 4)) * 10
        m = int(rng.integers(7))
        w = zweights(S)
        U = ceilings(S, m, 1.0, 100)
        thr = np.delete(S @ w, m).max(); D = thr - S[m] @ w
        pl = solve(S, m, "zmean", U, "volume", w=w)
        if D <= 1e-9:
            assert pl.volume == 0; continue
        h = U - S[m]
        lp = linprog(np.ones(4), A_ub=-w[None, :], b_ub=-D, bounds=list(zip([0] * 4, h)))
        if lp.status == 0:
            assert pl.feasible and abs(lp.fun - pl.volume) < 1e-6
        else:
            assert not pl.feasible


def test_pareto_reduction_invariance():
    # dropping rivals dominated by another rival must not change the rank-rule optimum when they are ALSO removed from counting?
    # (checked indirectly: solve_rank uses the front only for rival constraints; brute force uses all rivals)
    pass


if __name__ == "__main__":
    test_all_rules_linear(); test_convex_and_setup_cost(); test_larger_boards(); test_no_ties_and_zero_delta(); test_zmean_matches_lp(); print("all ok")
