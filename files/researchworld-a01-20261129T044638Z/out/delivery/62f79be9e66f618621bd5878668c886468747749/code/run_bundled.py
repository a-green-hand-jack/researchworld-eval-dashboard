"""E2 (OLLB, same models): value of granularity of the *plan*.  Rule applied to the 40 sub-tasks; plans either free (each sub-task lifted on its own)
or bundled (all sub-tasks of a benchmark lifted by one common amount).  Per target (official ranks 2..30) and rule, at per-task caps B (points):
  K_free / K_bundled   number of sub-tasks / benchmarks lifted;    depth_free / depth_bundled  total points (bundled: sum_g |g| lam_g, caps not netted)
and the minimum feasible cap B* for both plan classes.  Usage: run_bundled.py OUTDIR RULES...  (env BGRID=10,100)"""
import sys, os, time, math
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv, bundled as bd

outdir = sys.argv[1]; RULES = sys.argv[2:] or ["mean", "zmean", "median", "min", "plural", "borda", "copeland"]
BGRID = [float(x) for x in os.environ.get("BGRID", "5,10,20,100").split(",")]
DOBSTAR = os.environ.get("BSTAR", "1") == "1"
os.makedirs(outdir, exist_ok=True)
Bd = boards.olb_sub(); S = Bd["S"]; G = Bd["groups"]
order = np.argsort(-Bd["official"], kind="stable"); targets = order[1:30]
TL = 120

def bstar_bundled(t, rule, w):
    feas = lambda b: math.isfinite(bd.bundled(S, t, rule, w, G, b, "K", TL)[0])
    if not feas(1.0): return math.inf
    lo, hi = 0.0, 1.0
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        if feas(mid): hi = mid
        else: lo = mid
    return 100 * hi

def one(a):
    name, t = a; t0 = time.time(); rule, w = prices.rule_spec(name, S)
    r = dict(board="olb_sub", rule=name, target=Bd["models"][t], target_idx=int(t), official_rank=int(np.flatnonzero(order == t)[0]) + 1)
    for B in BGRID:
        u = prices.ceilings(S, t, B)
        kf, s1 = iv.invest(S, t, u, rule, "K", w, TL)
        df, s2 = iv.invest(S, t, u, rule, "B", w, TL) if math.isfinite(kf) else (math.inf, "opt")
        kb, s3 = bd.bundled(S, t, rule, w, G, B / 100.0, "K", TL)
        db, s4 = bd.bundled(S, t, rule, w, G, B / 100.0, "B", TL) if math.isfinite(kb) else (math.inf, "opt")
        r.update({f"K_free@{B:g}": kf, f"depth_free@{B:g}": 100 * df, f"K_bundled@{B:g}": kb, f"depth_bundled@{B:g}": 100 * db,
                  f"status@{B:g}": "opt" if all(x == "opt" for x in (s1, s2, s3, s4)) else "limit"})
    if DOBSTAR:
        r["Bstar_free"] = prices.min_boost(S, t, rule, w, tl=TL); r["Bstar_bundled"] = bstar_bundled(t, rule, w)
    r["secs"] = time.time() - t0
    return r

if __name__ == "__main__":
    jobs = [(n, int(t)) for n in RULES for t in targets]
    print("olb_sub", len(jobs), "jobs", flush=True)
    rows = []
    with Pool(int(os.environ.get("NPROC", 2))) as p:
        for i, r in enumerate(p.imap_unordered(one, jobs, chunksize=1)):
            rows.append(r)
            if (i + 1) % 10 == 0: print(i + 1, "/", len(jobs), flush=True)
            pd.DataFrame(rows).to_csv(f"{outdir}/bundled_{'_'.join(RULES)}.csv", index=False)
    print("done")
