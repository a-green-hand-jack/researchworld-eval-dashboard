"""Main sweep: for every (target, rule) the exact minimum investment to be strictly first.
Usage: python run_main.py DATASET CAP OUTDIR [NPROC] [RULES] [TOPN] [REFTOP]
  REFTOP: 'rule:N' additionally solves, for every selected rule, the top-N models of the ranking of `rule` (a common target set
  for paired comparisons across rules).
  RULES: comma-separated rule labels (default all); TOPN: targets are the top-TOPN models of each rule's ranking (default 79 helm / 40 olb)
  DATASET in {helm, olb};  CAP in {100, best, g99, gmax}  (ceiling on every task: 100 points / best score observed on that task /
  target score + 99th-percentile or maximum observed fine-tuning gain, OLB only)
Writes, incrementally and resumably, OUTDIR/parts/main_<dataset>_<cap>_<rule>.csv (one row per target) and
       OUTDIR/parts/frontier_<dataset>_<cap>_<rule>.csv (cost of the best plan using at most k tasks); merge.py joins them.
Every plan is re-verified by recomputing the leaderboard (core.verify); the script aborts on a failed check."""
import sys, os, time
import numpy as np, pandas as pd
from multiprocessing import Pool
from core import *
from core import _caps
from data import load

dataset, capname, outdir = sys.argv[1:4]
nproc = int(sys.argv[4]) if len(sys.argv) > 4 else 4
RULESEL = sys.argv[5].split(",") if len(sys.argv) > 5 and sys.argv[5] != "all" else None
TL = 120 if dataset == "helm" else 60          # HiGHS time limit (s) per MILP; a solve that hits it is flagged UNSOLVED
D = load(dataset)
S, rules = D["S"], D["rules"]
n, m = S.shape
if capname in ("100", "best"):
    cap_of = lambda t: 100.0 if capname == "100" else "best"
else:                                   # g99 / gmax: observed fine-tuning gain limits (OLB only)
    from data import olb_gain_limits
    assert dataset == "olb"
    GL, _ = olb_gain_limits(100 if capname == "gmax" else 99)
    cap_of = lambda t: np.minimum(100.0, S[t] + np.maximum(GL, 0.0))
KS = sorted({k for k in [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 57] if k <= m} | {m})
TOPN = int(sys.argv[6]) if len(sys.argv) > 6 else (79 if dataset == "helm" else 40)

def uniform_lift(S, t, rule, w, cap):
    c = np.minimum(_caps(S, cap), 100.0)
    def ok(d):
        S2 = S.copy(); S2[t] = np.maximum(S[t], np.minimum(c, S[t] + d))
        return is_first_row(S, t, S2[t], rule, w, PF)
    if ok(0.0): return 0.0
    if not ok(100.0): return INF
    lo, hi = 0.0, 100.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if ok(mid): hi = mid
        else: lo = mid
    return hi

def work(args):
    label, t = args
    rule, w = rules[label]
    cap = cap_of(t)
    rank_scores = RANK[label]
    rows, fr = [], []
    t0 = time.time()
    kw = {"time_limit": TL} if rule in ("borda", "wins", "condorcet") else {}
    p = solve(S, t, rule, cap=cap, w=w, **kw)
    assert verify(S, t, p, rule, w, cap, PF), (label, t, p)
    kmin = min_breadth(S, t, rule, cap, w, **kw)
    ul = uniform_lift(S, t, rule, w, cap)
    order_rank = 1 + int((rank_scores > rank_scores[t]).sum())
    rows.append(dict(dataset=dataset, cap=capname, rule=label, target=t, name=D["names"][t], init_rank=order_rank,
                     cost=p.cost, feasible=p.feasible, unsolved=("UNSOLVED" in p.note), min_breadth=kmin, uniform_lift=ul, note=p.note,
                     seconds=round(time.time() - t0, 3)))
    if p.feasible and p.cost > 0:
        for k in sorted(set(KS) | ({int(kmin)} if kmin != INF else set())):
            if k < kmin: continue
            if rule in ("min", "median"):
                pk = p
            elif rule == "geo" and capname != "100":
                continue                       # k-restricted geometric mean is exact only for a common ceiling
            else:
                pk = solve(S, t, rule, cap=cap, w=w, k=k, **kw)
            if pk.feasible:
                assert verify(S, t, pk, rule, w, cap, PF), (label, t, k)
            fr.append(dict(dataset=dataset, cap=capname, rule=label, target=t, k=k, cost=pk.cost, feasible=pk.feasible,
                           unsolved=("UNSOLVED" in pk.note)))
    return rows, fr

RANK = {label: ranking_scores(S, rule, w) for label, (rule, w) in rules.items()}
PF = borda_points(S)

def append(path, rows):
    pd.DataFrame(rows).to_csv(path, mode="a", header=not os.path.exists(path), index=False)

if __name__ == "__main__":
    import multiprocessing as mp
    labels = [l for l in rules if RULESEL is None or l in RULESEL]
    # targets: models in the top TOPN of the ranking of the rule (never the winner), shallow targets first
    jobs = []
    for label in labels:
        order = np.argsort(-RANK[label], kind="stable")
        jobs += [(pos, label, int(t)) for pos, t in enumerate(order[:TOPN]) if pos > 0]
    if len(sys.argv) > 7:
        ref, nref = sys.argv[7].split(":")
        oref = np.argsort(-RANK[ref], kind="stable")[1:int(nref) + 1]
        have = {(l, t) for _, l, t in jobs}
        jobs += [(99, l, int(t)) for l in labels for t in oref if (l, int(t)) not in have]
    jobs.sort(key=lambda j: j[0])
    pdir = os.path.join(outdir, "parts"); os.makedirs(pdir, exist_ok=True)
    pm = {l: os.path.join(pdir, f"main_{dataset}_{capname}_{l}.csv") for l in labels}
    pf = {l: os.path.join(pdir, f"frontier_{dataset}_{capname}_{l}.csv") for l in labels}
    done = {l: set(pd.read_csv(pm[l]).target) if os.path.exists(pm[l]) else set() for l in labels}
    todo = [(l, t) for pos, l, t in jobs if t not in done[l]]
    print(dataset, capname, "rules", labels, "TOPN", TOPN, "todo", len(todo), "of", len(jobs), flush=True)
    t0 = time.time()
    with mp.get_context("spawn").Pool(nproc, maxtasksperchild=20) as pool:
        for i, (a, b) in enumerate(pool.imap_unordered(work, todo, chunksize=1)):
            l = a[0]["rule"]
            append(pm[l], a)
            if b: append(pf[l], b)
            if i % 25 == 0: print(i + 1, "/", len(todo), round(time.time() - t0), "s", flush=True)
    print("done in", round(time.time() - t0), "s", flush=True)
