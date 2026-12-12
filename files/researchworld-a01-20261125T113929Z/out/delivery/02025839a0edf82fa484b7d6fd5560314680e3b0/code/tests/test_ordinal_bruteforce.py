"""Brute-force check of the ordinal MILPs and quantile greedy on small random instances (C0)."""
import itertools, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import rules as R, solvers as V, ordinal as O


def brute(inst, rule):
    lv = O.Levels(inst)
    n = inst.n
    best = np.inf
    choices = [range(lv.start[j], lv.start[j + 1]) for j in range(n)]
    for combo in itertools.product(*choices):
        y = np.zeros(lv.L); y[list(combo)] = 1
        x = lv.x_from(y)
        S2 = inst.S.copy(); S2[inst.t] = x
        rk = R.rank_of(R.aggregate(S2, rule), inst.t)
        if rk <= inst.r:
            best = min(best, float(lv.cost[list(combo)].sum()))
    return best


def run(seed):
    rng = np.random.default_rng(seed)
    M, n = 9, 4
    S = np.round(rng.random((M, n)), 2)
    t = int(rng.integers(M))
    sig = rng.uniform(0.1, 0.3, n)
    out = []
    for r in (1, 2):
        for gm in (1.0, 2.0):
            inst = V.Inst(S, t, sig, np.ones(n), gamma=gm, r=r)
            for name, f in (("borda", O.solve_borda), ("copeland", O.solve_copeland)):
                res = f(inst)
                b = brute(inst, (name,))
                out.append((seed, r, gm, name, res["cost"], b))
            for k in (1, 2, 3, 4):
                res = V.solve_quantile(inst, k)
                # brute force: x_j in {s_j} U {any rival score (any task) in [s_j,u_j)} + eta
                allv = np.unique(np.delete(S, t, axis=0))
                cands = [[inst.s[j]] + [v + V.ETA for v in allv if inst.s[j] <= v < inst.u[j]] for j in range(n)]
                b = np.inf
                for combo in itertools.product(*cands):
                    x = np.array(combo); S2 = inst.S.copy(); S2[t] = x
                    if R.rank_of(R.aggregate(S2, ("q", k)), t) <= r:
                        b = min(b, float(inst.cost_vec(x)))
                out.append((seed, r, gm, f"q{k}", res["cost"], b))
    return out


if __name__ == "__main__":
    bad = 0; tot = 0; mx = 0
    for seed in range(30):
        for (sd, r, gm, name, c, b) in run(seed):
            tot += 1
            d = abs(c - b) if np.isfinite(c) or np.isfinite(b) else 0
            if not (np.isfinite(c) == np.isfinite(b)) or d > 1e-5 * (1 + abs(b)):
                bad += 1; print("MISMATCH", sd, r, gm, name, c, b)
            elif np.isfinite(d):
                mx = max(mx, d)
    print("cases", tot, "mismatches", bad, "max abs diff", mx)
