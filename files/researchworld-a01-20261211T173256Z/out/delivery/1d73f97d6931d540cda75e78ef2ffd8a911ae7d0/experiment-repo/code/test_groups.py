"""Brute-force check of bundled-boost solvers (one common boost per bundle of tasks, each task clipped at its reach)."""
import sys, itertools, numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from ltb.rules import EPS, is_first, median_rank
from ltb import solvers as sv

def brute(S, t, reach, rule, groups):
    inst = sv.Inst(S, t, reach)
    vals = []
    for g in groups:
        c = {0.0}
        for j in g:
            for v in inst.R.ravel():
                d = v - inst.s[j] + EPS
                if d >= EPS - 1e-12 and d <= inst.u[g].max() + 1e-12: c.add(max(d, EPS))
        vals.append(sorted(c))
    best = np.inf
    for combo in itertools.product(*vals):
        d = np.zeros(inst.m)
        for g, x in zip(groups, combo): d[g] = np.minimum(x, inst.u[g])
        S2 = S.copy(); S2[t] = inst.s + d
        if is_first(rule, S2, t): best = min(best, d.sum())
    return best

def main(n, seed):
    rng = np.random.default_rng(seed); bad = tot = 0
    for it in range(n):
        N = rng.integers(4, 7); m = rng.integers(3, 6)
        S = rng.integers(0, 12, size=(N, m)).astype(float); t = int(rng.integers(0, N))
        perm = rng.permutation(m); cut = rng.integers(1, m); groups = [perm[:cut], perm[cut:]]
        reach = np.minimum(S[t] + rng.choice([3, 6, 20]), 15.0)
        inst = sv.Inst(S, t, reach)
        for rule in ["median", "min", "borda", "plurality"]:
            bf = brute(S, t, reach, rule, groups)
            if rule == "median": sol = sv.solve_quantile(inst, median_rank(m), groups=groups)
            elif rule == "min": sol = sv.solve_quantile(inst, m, groups=groups)
            elif rule == "borda": sol = sv.solve_borda(inst, groups=groups)
            else: sol = sv.solve_plurality(inst, groups=groups)
            tot += 1
            got = np.inf if sol is None else sol["depth"]
            if sol is not None:
                S2 = S.copy(); S2[t] = inst.s + sol["delta"]
                if not is_first(rule, S2, t): bad += 1; print("NOT FIRST", rule, it); continue
            if not ((np.isinf(bf) and np.isinf(got)) or abs(bf - got) < 1e-4):
                bad += 1; print("MISMATCH", rule, it, bf, got)
    print(f"{tot} checks, {bad} mismatches"); return bad

if __name__ == "__main__":
    sys.exit(1 if main(int(sys.argv[1]), int(sys.argv[2])) else 0)
