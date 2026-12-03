"""Plurality and Copeland CFP (cfp_ordinal.py) on the leaderboards.
  run_ordinal.py grid  {helm|oll} FIELD OUT.csv [nproc]   point estimates for every target of the grid, every cap, points and z (grid.csv columns)
  run_ordinal.py noise {helm|oll} REPS OUT.csv [nproc]    binomial score-noise bootstrap, ranks <= 20, ceiling caps, same replicate matrices as run_resample.py noise
Copeland ILPs stop at 60 s; one that ends without an incumbent is written with optimal=False and a NaN cost (unsolved, not infeasible)."""
import sys, time, numpy as np, pandas as pd, multiprocessing as mp
from run_grid import setup, targets_for, OLL_T
from load_data import *
from cfp_ordinal import *
MODE, LB = sys.argv[1], sys.argv[2]
TL = 60
SEEDBASE = 20261125

def solve(S, t, c, h, C):
    out = []
    cost, d, info = plurality_cfp(S, t, c, h, time_limit=TL); out.append(("plurality", cost, d, info))
    cost, d, info = copeland_cfp(S, t, c, h, time_limit=TL, C_full=C); out.append(("copeland", cost, d, info))
    return out

def rec(rule, cost, d, info, **kw):
    uns = (not np.isfinite(cost)) and not info.get("optimal", False)
    return dict(rule=rule, cost=np.nan if uns else cost, feasible=(None if uns else bool(np.isfinite(cost))), breadth=int((d > 1e-12).sum()) if d is not None else -1,
                l1=float(d.sum()) if d is not None else np.nan, optimal=info.get("optimal", False), **kw)

def grid_work(a):
    field, r, t = a
    S, names, caps_fn = setup(LB, field); M, n = S.shape; t0 = time.time()
    C = copeland_scores(S); sig = S.std(0); out = []
    for cn, h in caps_fn(S, t, S.max(0)).items():
        for unit, c in (("pts", np.ones(n)), ("z", 1 / sig)):
            for rule, cost, d, info in solve(S, t, c, h, C):
                out.append(rec(rule, cost, d, info, cap=cn, unit=unit, rank_mean=r, target=names[t], t=t, lb=LB, field=field))
    print(LB, field, r, "%.0fs" % (time.time() - t0), flush=True); return out

def noise_job(rep):
    S0, names, _ = setup(LB, "all"); M0, n0 = S0.shape
    rng = np.random.default_rng(np.random.SeedSequence([SEEDBASE, 1 if LB == "helm" else 2, 1, rep]))
    if LB == "helm":
        N = load_helm()["N"][0]; S = 100 * rng.binomial(N.astype(int), S0 / 100) / N
    else:
        N = np.array([541, 6511, 1324, 1192, 756, 12032.]); SL = np.array([1, 1.33366, 1, 1.31086, 1.25929, 1.11111])
        RAW = load_oll()[[x + " Raw" for x in OLL_T]].values
        S = S0 + SL * 100 * (rng.binomial(N.astype(int), RAW) / N - RAW)
    S = np.clip(S, 0, 100); C = copeland_scores(S); sig = S.std(0); rows = []
    for r, t in targets_for(LB, S0):
        if r > 20: continue
        for unit, c in (("pts", np.ones(n0)), ("z", 1 / sig)):
            for rule, cost, d, info in solve(S, t, c, 100 - S[t], C):
                x = rec(rule, cost, d, info, rep=rep, rank0=r, unit=unit); x.pop("l1"); rows.append(x)
    print("noise", LB, rep, flush=True); return rows

if __name__ == "__main__":
    if MODE == "grid":
        field, out = sys.argv[3], sys.argv[4]; npr = int(sys.argv[5]) if len(sys.argv) > 5 else 2
        S, names, _ = setup(LB, field)
        with mp.Pool(npr) as pool: res = pool.map(grid_work, [(field, r, t) for r, t in targets_for(LB, S)], chunksize=1)
        pd.DataFrame([x for rr in res for x in rr]).to_csv(out, index=False)
    else:
        reps, out = int(sys.argv[3]), sys.argv[4]; npr = int(sys.argv[5]) if len(sys.argv) > 5 else 2
        res = []
        with mp.Pool(npr) as p:
            for rr in p.imap_unordered(noise_job, range(reps), chunksize=1):
                res.append(rr); pd.DataFrame([x for r_ in res for x in r_]).assign(lb=LB).to_csv(out + ".partial", index=False)
        pd.DataFrame([x for r_ in res for x in r_]).assign(lb=LB).to_csv(out, index=False)
