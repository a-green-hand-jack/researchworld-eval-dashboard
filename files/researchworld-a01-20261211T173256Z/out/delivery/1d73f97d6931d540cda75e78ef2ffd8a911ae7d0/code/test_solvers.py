"""Brute-force verification of the exact solvers on small random instances.  Usage: python code/test_solvers.py [n_instances] [seed]
For each instance and rule, enumerate every plan whose boosted task scores lie in {s_j} U {R_qj + EPS} (the only places an optimum
can sit for comparison-based rules) and compare min breadth and min depth with the solver; plans are checked with rules.is_first."""
import sys, itertools, numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from ltb.rules import EPS, is_first, median_rank
from ltb import solvers as sv

def verify(inst_S, t, reach, rule, **kw):
    S = inst_S; inst = sv.Inst(S, t, reach)
    cands = []
    for j in range(inst.m):
        vals = sorted(set([inst.s[j]] + [v + EPS for v in inst.R.ravel() if v + EPS >= inst.s[j] and v + EPS <= inst.reach[j] + 1e-12]))
        cands.append(vals)
    best_depth, best_k = np.inf, None; best_by_k = {}
    for combo in itertools.product(*cands):
        d = np.array(combo) - inst.s
        S2 = S.copy(); S2[t] = inst.s + d
        if is_first(rule, S2, t, **kw):
            k = int((d > 1e-12).sum()); dep = d.sum()
            best_by_k[k] = min(best_by_k.get(k, np.inf), dep)
    if not best_by_k: return None
    kmin = min(best_by_k); return kmin, min(best_by_k.values()), best_by_k[kmin], best_by_k

def solver_for(rule, inst, **kw):
    m = inst.m
    if rule == "median": return sv.solve_quantile(inst, median_rank(m))
    if rule == "min": return sv.solve_quantile(inst, m)
    if rule == "borda": return sv.solve_borda(inst, mode="breadth")
    if rule == "plurality": return sv.solve_plurality(inst, mode="breadth")
    if rule == "copeland": return sv.solve_copeland(inst, mode="breadth")
    raise ValueError

def check_frontier(S, t, reach, rule, bf, inst):
    """min depth with at most k tasks, k=1..m, vs brute force."""
    bad = 0
    for k in range(1, inst.m + 1):
        want = min([dep for kk, dep in bf[3].items() if kk <= k], default=None)
        got = {"borda": sv.solve_borda, "plurality": sv.solve_plurality, "copeland": sv.solve_copeland}[rule](inst, mode="depth", k=k)
        if (want is None) != (got is None) or (want is not None and abs(want - got["depth"]) > 1e-4):
            bad += 1; print("FRONTIER MISMATCH", rule, k, want, got and got["depth"])
    return bad

def main(n=60, seed=0):
    rng = np.random.default_rng(seed); bad = 0; tot = 0; infeas = 0
    for it in range(n):
        N = rng.integers(4, 7); m = rng.integers(2, 5)
        S = rng.integers(0, 12, size=(N, m)).astype(float)
        t = int(rng.integers(0, N)); B = float(rng.choice([2, 4, 8, 20]))
        reach = np.minimum(S[t] + B, 15.0)
        for rule in ["median", "min", "borda", "plurality", "copeland"]:
            bf = verify(S, t, reach, rule)
            inst = sv.Inst(S, t, reach); sol = solver_for(rule, inst)
            tot += 1
            if (bf is None) != (sol is None):
                bad += 1; print("FEAS MISMATCH", rule, it, bf, sol and sol["k"]); continue
            if bf is None: infeas += 1; continue
            if rule in ("borda", "plurality", "copeland"): bad += check_frontier(S, t, reach, rule, bf, inst)
            kmin, dmin, dk, _ = bf
            S2 = S.copy(); S2[t] = inst.s + sol["delta"]
            ok_first = is_first(rule, S2, t)
            if not (ok_first and sol["k"] == kmin and abs(sol["depth"] - dk) < 1e-4):
                bad += 1; print("MISMATCH", rule, it, "bf", kmin, dk, "solver", sol["k"], sol["depth"], ok_first)
    print(f"{tot} checks, {infeas} infeasible, {bad} mismatches")
    return bad

if __name__ == "__main__":
    sys.exit(1 if main(int(sys.argv[1]) if len(sys.argv) > 1 else 60, int(sys.argv[2]) if len(sys.argv) > 2 else 0) else 0)
