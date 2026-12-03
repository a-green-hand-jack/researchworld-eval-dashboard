"""C0: naive attacks vs the exact optimum. Directions: uniform-sigma (delta = c sigma), uniform-points (delta = c), gap-proportional
(delta_j ~ best rival score - s_j on that task), weakest-k (the k weakest tasks vs the leader raised equally in sigma units, best k),
and, for cardinal rules, greedy marginal-gain steps. Scalar c (or k) by bisection on the verified rank. Score space, r=1, ceiling (a)."""
import os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data, rules as R, solvers as V
from src.arena import Arena

ETA = 1e-7
ap_board = sys.argv[1]; ntop = int(sys.argv[2]) if len(sys.argv) > 2 else 40
shard = int(sys.argv[3]) if len(sys.argv) > 3 else 0; nshards = int(sys.argv[4]) if len(sys.argv) > 4 else 1
# optional 5th argument: resume -- only targets not yet in any naive_<board>_s*.parquet, written to shard file number 100+shard
resume = len(sys.argv) > 5 and sys.argv[5] == "resume"
board = data.load_helm() if ap_board == "helm" else data.load_oll_leaf()
ar = Arena(board)
RULES = {"mean": ("pm", 1), "geomean": ("pm", 0), "min": ("pm", -np.inf), "median": ("q", ar.kmed), "borda": ("borda",), "copeland": ("copeland",)}
CARD = ["mean", "geomean", "min", "median"]
if os.environ.get("NO_ORDINAL"):                   # reduced mode: Borda and Copeland re-rank all models at every bisection step (hours per OLL target)
    RULES = {k: v for k, v in RULES.items() if k in CARD}


def ok(inst, rule, x):
    S2 = inst.S.copy(); S2[inst.t] = np.minimum(np.maximum(x, inst.s), inst.u)
    return R.rank_of(R.aggregate(S2, rule), inst.t) <= inst.r


def line(inst, rule, direction, cmax=1e3):
    """smallest scale c with x = s + c*direction (capped at u, +eta on touched) reaching rank r; returns cost or inf."""
    def x_of(c):
        d = np.minimum(c * direction, inst.u - inst.s)
        return inst.s + np.where(d > 0, d + ETA, 0)
    if not ok(inst, rule, x_of(cmax)):
        return np.inf
    lo, hi = 0.0, cmax
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if ok(inst, rule, x_of(mid)) else (mid, hi)
    return inst.cost_vec(x_of(hi))             # cost of the verified point, eta slack included (the optimum is an infimum)


def weakest_k(inst, rule):
    best = np.inf
    gap = (inst.S[ar.order[0] if ar.order[0] != inst.t else ar.order[1]] - inst.s) / inst.sigma
    order = np.argsort(-gap)
    for k in sorted({1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, inst.n} & set(range(1, inst.n + 1))):
        dirn = np.zeros(inst.n); dirn[order[:k]] = inst.sigma[order[:k]]
        best = min(best, line(inst, rule, dirn))
    return best


def greedy(inst, rule, step=0.02, maxit=4000):
    x = inst.s.copy(); cur = R.aggregate(np.vstack([inst.S[:inst.t], x, inst.S[inst.t + 1:]]), rule)[inst.t]
    for _ in range(maxit):
        xe = np.where(x > inst.s, x + ETA, x)
        if ok(inst, rule, xe):
            return inst.cost_vec(xe)
        best, bj = -np.inf, -1
        for j in range(inst.n):
            if x[j] >= inst.u[j]:
                continue
            x2 = x.copy(); x2[j] = min(inst.u[j], x[j] + step * inst.sigma[j])
            S2 = inst.S.copy(); S2[inst.t] = x2
            v = R.aggregate(S2, rule)[inst.t]
            c = inst.cost_vec(x2) - inst.cost_vec(x)
            gain = (v - cur) / max(c, 1e-300)
            if gain > best:
                best, bj = gain, j
        if bj < 0:
            return np.inf
        x[bj] = min(inst.u[bj], x[bj] + step * inst.sigma[bj])
        cur = R.aggregate(np.vstack([inst.S[:inst.t], x, inst.S[inst.t + 1:]]), rule)[inst.t]
    return np.inf


rows = []
t0 = time.time()
todo = [int(x) for x in ar.order[:ntop]]
if resume:
    import glob
    done = set(pd.concat([pd.read_parquet(f) for f in glob.glob(f"results/raw/naive_{ap_board}_s*.parquet")]).target)
    todo = [t for t in todo if t not in done]
    print(f"resume: {len(done)} targets done, {len(todo)} left", flush=True)
NTAG = os.environ.get("NAIVE_TAG", "naive")      # NAIVE_TAG=calib_naive: timing runs that do not touch the real shards
out = f"results/raw/{NTAG}_{ap_board}_s{100 + shard if resume else shard}.parquet"
for t in todo[shard::nshards]:
    for g in (1.0, 2.0):
        inst = ar.inst(t, g, "score", 1)
        leader = ar.order[0] if ar.order[0] != t else ar.order[1]
        gapd = np.maximum(inst.S[np.delete(np.arange(ar.M), t)].max(0) - inst.s, 0)
        for nm, rule in RULES.items():
            r = dict(target=t, rule=nm, gamma=g,      # the optimum is read from the main grid (analysis/naive.py), not re-solved here
                     uniform_sigma=line(inst, rule, inst.sigma), uniform_points=line(inst, rule, np.ones(ar.n)),
                     gap_prop=line(inst, rule, gapd + 1e-12), weakest_k=weakest_k(inst, rule))
            r["greedy"] = greedy(inst, rule) if (nm in CARD and g == 2.0 and t in [int(x) for x in ar.order[:10]]) else np.nan
            rows.append(r)
    print(f"{os.environ.get('PROGRESS_PREFIX', 'PROGRESS')} naive {ap_board}: target {t} {time.time()-t0:.0f}s cpu {time.process_time():.0f}s", flush=True)
    pd.DataFrame(rows).to_parquet(out)
