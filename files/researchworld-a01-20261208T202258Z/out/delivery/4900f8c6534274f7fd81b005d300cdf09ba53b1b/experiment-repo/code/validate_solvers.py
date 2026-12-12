"""E1: exact solvers vs brute-force lattice enumeration on random small instances (integer scores, step 1)."""
import itertools, sys, json, time
import numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import solvers as sv

def brute(S, t, rule, k, caps, a, eps, wvec):
    n, m = S.shape
    best = sv.INF
    ranges = [range(0, int(min(caps[j], 100 - S[t, j])) + 1) for j in range(m)]
    for d in itertools.product(*ranges):
        d = np.array(d, float)
        if (d > 0).sum() > k: continue
        c = a @ d
        if c >= best: continue
        S2 = S.copy(); S2[t] += d
        if sv.is_first(S2, t, rule, eps, wvec): best = c
    return best

def run(seed_count=40, seed=0):
    rng = np.random.default_rng(seed); rows = []; bad = 0
    cfgs = [("wmean", 3), ("wmean", 4), ("median", 3), ("median", 4), ("median", 5), ("trimmed", 5), ("min", 3), ("min", 4),
            ("borda", 3), ("borda", 4), ("plurality", 3), ("plurality", 4), ("copeland", 3), ("copeland", 4)]
    for rule, m in cfgs:
        for it in range(seed_count):
            n = int(rng.integers(3, 8 if m <= 4 else 6))
            S = rng.integers(0, 12, size=(n, m)).astype(float)
            t = int(rng.integers(n))
            caps = rng.integers(0, 4 if rule == 'trimmed' else 6, size=m).astype(float)
            a = rng.integers(1, 4, size=m).astype(float) if it % 2 else np.ones(m)
            sc = 2.0 if ((rule == "median" and m % 2 == 0) or rule == "trimmed") else 1.0   # half-integer lattice (even median; ties inside the trimmed block)
            S, caps = S * sc, caps * sc
            step = np.ones(m) * sc; wvec = np.ones(m) if rule == "wmean" else None
            eps = sc * 1.0 if rule not in sv.INTEGER_RULES else 0.0
            for k in range(1, m + 1):
                c_ex, d, st = sv.solve(S, t, rule, k, caps, a, step, eps, wvec)
                c_bf = brute(S, t, rule, k, caps, a, eps, wvec)
                ok = (np.isinf(c_ex) and np.isinf(c_bf)) or abs(c_ex - c_bf) < 1e-4
                if ok and d is not None and np.isfinite(c_ex):  # solution must itself win, within caps and breadth
                    S2 = S.copy(); S2[t] += d
                    ok = sv.is_first(S2, t, rule, eps, wvec) and (d > 0).sum() <= k and np.all(d <= caps + 1e-9)
                rows.append(dict(rule=rule, m=m, n=n, k=k, solver=c_ex if np.isfinite(c_ex) else None, brute=c_bf if np.isfinite(c_bf) else None, ok=bool(ok)))
                if not ok:
                    bad += 1
                    if bad < 6: print("MISMATCH", rule, m, n, k, c_ex, c_bf, flush=True)
    return rows, bad

if __name__ == "__main__":
    t0 = time.time(); rows, bad = run(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
    import collections
    agg = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        a = agg[(r["rule"], r["m"])]; a[0] += 1; a[1] += r["ok"]
    out = {f"{k[0]}_m{k[1]}": {"cases": v[0], "agree": v[1]} for k, v in agg.items()}
    print(json.dumps(out, indent=1)); print("total", len(rows), "mismatches", bad, "time", round(time.time() - t0, 1))
    # trimmed-mean MILP (used for all m) vs the independent sorted-assignment MILP, random continuous instances with m up to 10
    rng = np.random.default_rng(5); tbad = 0; tn = 40
    for it in range(tn):
        m = int(rng.integers(5, 11)); S = rng.uniform(0, 100, (6, m)); t = int(rng.integers(6)); caps = rng.uniform(0, 30, m); a = rng.uniform(.5, 2, m)
        k = int(rng.integers(1, m + 1)); v = sv.values(S, "trimmed"); th = np.delete(v, t).max() + 0.1
        c1 = sv.solve_trimmed(S[t], th, caps, a, k)[0]; c2 = sv.solve_lstat(S[t], sv.rule_weights("trimmed", m), th, caps, a, k)[0]
        tbad += not ((np.isinf(c1) and np.isinf(c2)) or abs(c1 - c2) < 1e-4)
    print("trimmed MILP vs sorted MILP:", tn, "cases", tbad, "mismatches")
    json.dump(dict(summary=out, total=len(rows), mismatches=bad, trimmed_vs_sorted_milp=dict(cases=tn, mismatches=int(tbad))), open("/hutian/repo/results/validation_solvers.json", "w"), indent=1)
