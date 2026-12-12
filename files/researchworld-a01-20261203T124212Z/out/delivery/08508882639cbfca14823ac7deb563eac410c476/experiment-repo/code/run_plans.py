"""Per-task plan levels of the cheapest (linear-cost) plans for the common target set (the 30 models at mean-ranking
positions 2..31), every rule.  Same solver and settings as run_main.py; every plan is re-verified.
Usage: python run_plans.py DATASET CAP OUTDIR [NPROC]     -> OUTDIR/plans_<dataset>_<cap>.csv
One row per (rule, target, raised task): score (before), level (the plan's landing level, an infimum: the plan has to
exceed it by an arbitrarily small epsilon), gain = level - score (points).  Targets whose own cost is 0, or for which first place is
unreachable under the ceiling, have no rows (see main_<dataset>_<cap>.csv for them)."""
import sys, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from core import *
from data import load, olb_gain_limits

dataset, capname, outdir = sys.argv[1:4]
nproc = int(sys.argv[4]) if len(sys.argv) > 4 else 4
D = load(dataset); S, rules = D["S"], D["rules"]
PF = borda_points(S)
TL = 120 if dataset == "helm" else 60
if capname in ("100", "best"):
    cap_of = lambda t: 100.0 if capname == "100" else "best"
else:
    GL, _ = olb_gain_limits(100 if capname == "gmax" else 99)
    cap_of = lambda t: np.minimum(100.0, S[t] + np.maximum(GL, 0.0))

def work(a):
    label, t = a
    rule, w = rules[label]
    cap = cap_of(t)
    kw = {"time_limit": TL} if rule in ("borda", "wins", "condorcet") else {}
    p = solve(S, t, rule, cap=cap, w=w, **kw)
    if p.feasible: assert verify(S, t, p, rule, w, cap, PF), (label, t)
    rows = []
    if p.feasible and p.levels is not None:
        for j in range(S.shape[1]):
            if not np.isnan(p.levels[j]):
                rows.append(dict(dataset=dataset, cap=capname, rule=label, target=t, name=D["names"][t], task=D["tasks"][j],
                                 task_idx=j, score=S[t, j], level=p.levels[j], gain=p.levels[j] - S[t, j], plan_cost=p.cost,
                                 plan_breadth=p.breadth))
    return rows

if __name__ == "__main__":
    mean = pd.read_csv(os.path.join(outdir, f"main_{dataset}_100.csv")); mean = mean[mean.rule == "mean"]
    targets = sorted(mean[mean.init_rank <= 31].target)
    assert len(targets) == 30
    jobs = [(l, int(t)) for l in rules for t in targets]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(nproc) as pool:
        res = pool.map(work, jobs, chunksize=1)
    pd.DataFrame([r for rs in res for r in rs]).to_csv(os.path.join(outdir, f"plans_{dataset}_{capname}.csv"), index=False)
    print("done", len(jobs))
