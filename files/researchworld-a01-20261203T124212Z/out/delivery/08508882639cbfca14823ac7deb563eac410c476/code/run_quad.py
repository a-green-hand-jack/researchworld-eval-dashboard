"""Convex-cost sensitivity: exact minimum of sum_j D_j^2 (squared points) for the (rule, target) pairs of the main sweep.
Usage: python run_quad.py DATASET CAP RESULTS_DIR [NPROC]   (reads RESULTS_DIR/main_<dataset>_<cap>.csv; writes quad_<dataset>_<cap>.csv)"""
import sys, os, time
import numpy as np, pandas as pd
from core import *
from data import load

dataset, capname, R = sys.argv[1:4]
nproc = int(sys.argv[4]) if len(sys.argv) > 4 else 4
TL = 120 if dataset == "helm" else 60
D = load(dataset); S, rules = D["S"], D["rules"]
if capname in ("100", "best"):
    cap_of = lambda t: 100.0 if capname == "100" else "best"
else:
    from data import olb_gain_limits
    GL, _ = olb_gain_limits(100 if capname == "gmax" else 99)
    cap_of = lambda t: np.minimum(100.0, S[t] + np.maximum(GL, 0.0))
PF = borda_points(S)

def work(a):
    label, t = a
    rule, w = rules[label]; cap = cap_of(t)
    kw = {"time_limit": TL} if rule in ("borda", "wins", "condorcet") else {}
    t0 = time.time()
    p = solve_quad(S, t, rule, cap=cap, w=w, **kw)
    if p.feasible: assert verify(S, t, p, rule, w, cap, PF, cost_pow=2.0), (label, t)
    # the squared-cost plan's own linear cost (points) and the breadth of the plan
    pts = 0.0 if (p.levels is None or not p.feasible) else float(np.nansum(p.levels - S[t]))
    return dict(dataset=dataset, cap=capname, rule=label, target=t, cost2=p.cost, feasible=p.feasible,
                unsolved=("UNSOLVED" in p.note), breadth2=p.breadth if p.feasible else np.nan, points_of_quad_plan=pts,
                seconds=round(time.time() - t0, 3))

if __name__ == "__main__":
    import multiprocessing as mp
    m = pd.read_csv(os.path.join(R, f"main_{dataset}_{capname}.csv"))
    jobs = [(r.rule, int(r.target)) for r in m.itertuples() if r.cost > 0 and r.feasible]
    out = os.path.join(R, "parts", f"quad_{dataset}_{capname}.csv")
    done = set(map(tuple, pd.read_csv(out)[["rule", "target"]].values)) if os.path.exists(out) else set()
    jobs = [j for j in jobs if j not in done]
    print(dataset, capname, "todo", len(jobs), flush=True)
    t0 = time.time()
    with mp.get_context("spawn").Pool(nproc, maxtasksperchild=20) as pool:
        for i, row in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            pd.DataFrame([row]).to_csv(out, mode="a", header=not os.path.exists(out), index=False)
            if i % 50 == 0: print(i + 1, "/", len(jobs), round(time.time() - t0), "s", flush=True)
    print("done in", round(time.time() - t0), "s", flush=True)
