"""Tests of invest_ext.py against independent computations on random small instances.
 (1) depth_w with the points schedule equals invest.depth;
 (2) depth_w for rank rules and kth/min/max with other schedules equals an enumeration over breakpoint levels with the same price;
 (3) depth_w for p-means (convex programme) equals a generic SLSQP solve (feasible, never cheaper) and the SLSQP optimum is within 1e-5;
 (4) depth_atmost_k equals enumeration over task subsets (score rules: restricted exact solver) / over breakpoint levels with a cardinality limit (rank rules)."""
import sys, itertools, numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, invest_ext as E
from scipy.optimize import minimize

def brute_w(X, t, rule, cap, s, gam, kmax=None):
    m = X.shape[1]; x = X[t]; lv = []; cc = I.caps(X, t, cap)
    allv = np.unique(np.delete(X, t, 0))
    for j in range(m):
        if rule in I.RANK_RULES: lv.append([x[j]] + I._task_levels(X, t, cap, j, full=False))
        else:        # score rules: thresholds are scores of any other model on any task
            L = np.unique(np.minimum(np.concatenate([allv + I.ETA, [cc[j]]]), cc[j])); lv.append([x[j]] + [l for l in L if l > x[j] + 1e-12])
    best = np.inf
    for combo in itertools.product(*lv):
        y = np.array(combo)
        if kmax is not None and (y > x + 1e-12).sum() > kmax: continue
        cost = np.sum(((y - x) / s) ** gam)
        if cost < best and I.oracle_first(X, t, y, rule): best = cost
    return best

def slsqp(X, t, rule, cap, s, gam):
    x = X[t]; c = caps = I.caps(X, t, cap); m = len(x); tau = I._threshold(X, t, rule)
    best = np.inf
    for trial in range(6):
        rng = np.random.default_rng(trial); y0 = np.clip(x + rng.random(m) * (c - x), x, c)
        f = lambda y: np.sum(((y - x) / s) ** gam)
        con = {"type": "ineq", "fun": lambda y: I.aggregate(y[None], rule)[0] - tau - 1e-9}
        r = minimize(f, y0, bounds=list(zip(x, c)), constraints=[con], method="SLSQP", options={"maxiter": 500, "ftol": 1e-13})
        if r.success and con["fun"](r.x) >= -1e-10: best = min(best, f(r.x))
    return best

def main(trials=60, seed=3):
    rng = np.random.default_rng(seed); bad = cnt = 0
    for trial in range(trials):
        n = int(rng.integers(3, 6)); m = int(rng.integers(3, 6))
        X = np.round(rng.random((n, m)), 1 + trial % 2) if trial % 2 else rng.random((n, m))
        t = int(rng.integers(n)); cap = [("top", 1), ("rel", 0.3), ("top", 2), ("abs",)][trial % 4]
        sig = 0.05 + rng.random(m)
        for unit in ["pts", "sig", "head", "pts2", "sig2", "head2"]:
            s, gam = E.schedule(X, t, unit, sig)
            for rule in list(I.RANK_RULES[:1]) + ["plurality", "copeland", ("kth", 1), ("kth", 2), ("pmean", -np.inf), ("pmean", np.inf), ("pmean", 1), ("pmean", 0), ("pmean", -1)]:
                v = E.depth_w(X, t, rule, cap, s, gam); cnt += 1
                if unit == "pts":
                    d0 = I.depth(X, t, rule, cap)
                    if not (np.isinf(v) and np.isinf(d0)) and abs(v - d0) > 1e-6: bad += 1; print("PTS", trial, rule, cap, v, d0)
                if rule in I.RANK_RULES or rule[0] == "kth" or rule[1] in (np.inf, -np.inf):
                    if m <= 4 and n <= 5:
                        b = brute_w(X, t, rule, cap, s, gam)
                        if not (np.isinf(v) and np.isinf(b)) and abs(v - b) > 1e-4 * max(1, abs(b)): bad += 1; print("BRUTE", trial, unit, rule, cap, v, b)
                else:
                    if np.isfinite(v) and v > 0:
                        sv = slsqp(X, t, rule, cap, s, gam)
                        if sv < v - 1e-6 * max(1, v) or v > sv * (1 + 1e-4) + 1e-8 and np.isfinite(sv):
                            bad += 1; print("SLSQP", trial, unit, rule, cap, v, sv)
        # frontier
        for rule in list(I.RANK_RULES[:1]) + ["plurality", "copeland", ("kth", 2), ("pmean", -np.inf), ("pmean", 1), ("pmean", 0)]:
            for k in range(1, m + 1):
                v = E.depth_atmost_k(X, t, rule, cap, k); cnt += 1
                if rule in I.RANK_RULES or rule[0] == "kth" or rule == ("pmean", -np.inf):
                    if m <= 4 and n <= 5:
                        b = brute_w(X, t, rule, cap, np.ones(m), 1.0, kmax=k)
                        if not (np.isinf(v) and np.isinf(b)) and abs(v - b) > 1e-5: bad += 1; print("KBRUTE", trial, rule, cap, k, v, b)
                else:   # enumerate sets with the exact restricted solver
                    b = np.inf
                    for S in itertools.combinations(range(m), k):
                        b = min(b, E._waterfill_set(X, t, rule, cap, S) if rule != ("pmean", 1) else (lambda: (lambda c: (m * (I._threshold(X, t, rule) + 1e-11) - X[t].sum()) if sum(sorted(c - X[t])[::-1][:0]) == 0 and np.sort(c - X[t])[::-1][:k].sum() >= m * (I._threshold(X, t, rule) + 1e-11) - X[t].sum() else np.inf)(I.caps(X, t, cap)))())
                    if I.oracle_first(X, t, X[t], rule): b = 0.0
                    if not (np.isinf(v) and np.isinf(b)) and abs(v - b) > 1e-5 * max(1, abs(b)): bad += 1; print("KSET", trial, rule, cap, k, v, b)
    print("checks", cnt, "mismatches", bad); return bad

if __name__ == "__main__":
    sys.exit(1 if main() else 0)
