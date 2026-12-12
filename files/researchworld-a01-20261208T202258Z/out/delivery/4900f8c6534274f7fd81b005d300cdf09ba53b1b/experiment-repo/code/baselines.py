"""E1/C6: naive strategies and the single-best-rival bound against the exact optimum.
Usage: baselines.py BOARD NPROC -> results/baselines_<board>.csv.gz (+ results/baselines_<board>.json summary).
Setting: dedup board, K=20 contenders, cap B, eps=0.1, raw points, breadth unrestricted. Exact = the solver of solvers.py.
Strategies (all operate on the modified board and stop at the first intervention for which the target ranks first under the rule):
  uniform      raise every task by the same amount lambda (clipped at the caps); smallest lambda (bisection)
  worst_first  tasks in order of decreasing cap (largest deficit to the field best first), each raised to its cap; last one partial
  greedy       steps of 1 point on the task with the largest gain in the margin (target's value minus best rival's value)
  random_k     k = ceil(m/2) tasks drawn at random (5 draws), the exact optimum restricted to them (mean over feasible draws)
  rival_bound  lower bound: max over the 30 strongest rivals of the exact cost of beating that rival alone (continuous rules only)
Continuous (non-lattice) interventions are used for the first three; for integer rules this ignores the score step (< m*step difference)."""
import sys, os, time
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards as B, solvers as sv

name = sys.argv[1]; NPROC = int(sys.argv[2]) if len(sys.argv) > 2 else 2
board = B.helm_board(True) if name == "helm" else B.ollb_board(True)
m = board.m
RULES = ["mean", "zmean", "median", "trimmed", "min", "borda", "plurality", "copeland"]
if name == "ollb":
    RULES = ["mean", "zmean", "median", "trimmed", "min", "plurality"]  # Borda/Copeland on n=2561 are O(n^2) per evaluation
W = {"mean": np.ones(m) / m, "zmean": (1 / board.sd) / (1 / board.sd).sum()}
CONT = ("mean", "zmean", "median", "trimmed", "min")


def rv(rule):
    return ("wmean", W[rule]) if rule in W else (rule, None)


def first(S, t, rule):
    r, w = rv(rule); return sv.is_first(S, t, r, B.EPS, w)


def margin(S, t, rule):
    r, w = rv(rule); v = sv.values(S, r, w); return v[t] - np.delete(v, t).max()


def q(d, rule, caps):
    """Integer rules live on the score lattice (step per task): round raises up to the lattice, within the lattice caps."""
    if rule not in sv.INTEGER_RULES: return d
    st = np.asarray(board.step); return np.minimum(np.ceil(d / st - 1e-9) * st, np.floor(caps / st + 1e-9) * st)


def ev(t, d, rule, caps):
    S2 = board.S.copy(); S2[t] += q(d, rule, caps); S2 = np.round(S2, 9); return first(S2, t, rule)


def mg(t, d, rule, caps):
    S2 = board.S.copy(); S2[t] += q(d, rule, caps); S2 = np.round(S2, 9); return margin(S2, t, rule)


def uniform(t, rule, caps):
    if not ev(t, caps, rule, caps):
        return np.nan
    lo, hi = 0.0, caps.max()
    for _ in range(40):
        mid = (lo + hi) / 2
        if ev(t, np.minimum(mid, caps), rule, caps): hi = mid
        else: lo = mid
    return float(q(np.minimum(hi, caps), rule, caps).sum())


def worst_first(t, rule, caps):
    if not ev(t, caps, rule, caps):
        return np.nan
    d = np.zeros(m); done = 0.0
    for j in np.argsort(-caps):
        d[j] = caps[j]
        if ev(t, d, rule, caps):
            lo, hi = 0.0, caps[j]
            for _ in range(40):
                mid = (lo + hi) / 2; d[j] = mid
                if ev(t, d, rule, caps): hi = mid
                else: lo = mid
            d[j] = hi; return float(q(d, rule, caps).sum())
    return np.nan


def greedy(t, rule, caps, h=1.0):
    d = np.zeros(m)
    for _ in range(5000):
        if ev(t, d, rule, caps):
            return float(q(d, rule, caps).sum())
        cur = mg(t, d, rule, caps); best = None
        for j in range(m):
            if d[j] >= caps[j] - 1e-12: continue
            inc = min(h, caps[j] - d[j]); d2 = d.copy(); d2[j] += inc
            gain = mg(t, d2, rule, caps) - cur
            key = (gain, caps[j] - d[j])
            if best is None or key > best[0]: best = (key, j, inc)
        if best is None: return np.nan
        _, j, inc = best
        d[j] += inc
        if ev(t, d, rule, caps):  # refine the last increment
            lo, hi = d[j] - inc, d[j]
            for _ in range(30):
                mid = (lo + hi) / 2; d[j] = mid
                if ev(t, d, rule, caps): hi = mid
                else: lo = mid
            d[j] = hi; return float(q(d, rule, caps).sum())
    return np.nan


def exact_with(t, rule, caps):
    r, w = rv(rule); c, d, st = sv.solve(board.S, t, r, m, caps, np.ones(m), board.step, B.EPS, w)
    return c if (np.isfinite(c) and st == 0) else np.nan


def random_k(t, rule, caps, rng, ndraw=5):
    k = int(np.ceil(m / 2)); out = []
    for _ in range(ndraw):
        sel = rng.choice(m, k, replace=False); c2 = np.zeros(m); c2[sel] = caps[sel]
        out.append(exact_with(t, rule, c2))
    out = np.array(out)
    return float(np.nanmean(out)) if (~np.isnan(out)).any() else np.nan, float(np.mean(~np.isnan(out)))


def rival_bound(t, rule, caps):
    if rule not in CONT: return np.nan
    r, w = rv(rule); v = sv.values(board.S, r, w); top = [i for i in np.argsort(-v) if i != t][:30]
    best = 0.0
    for i in top:
        S2 = board.S[[t, i]]
        c, d, st = sv.solve(S2, 0, r, m, caps, np.ones(m), board.step, B.EPS, w)
        if not np.isfinite(c): return np.nan
        best = max(best, c)
    return float(best)


def one(t):
    rng = np.random.default_rng(1000 + t); caps = B.caps_for(board, t, "B"); rows = []
    for rule in RULES:
        t0 = time.time()
        row = dict(board=board.name, target=board.models[t], rank_official=int(board.rank_official[t]), rule=rule)
        row["exact"] = exact_with(t, rule, caps)
        row["uniform"] = uniform(t, rule, caps); row["worst_first"] = worst_first(t, rule, caps); row["greedy"] = greedy(t, rule, caps)
        row["random_k"], row["random_k_feasible"] = random_k(t, rule, caps, rng); row["rival_bound"] = rival_bound(t, rule, caps)
        row["secs"] = time.time() - t0; rows.append(row)
    print(f"HUTIAN_PROGRESS baselines target {board.models[t]} done", flush=True)
    return rows


if __name__ == "__main__":
    targets = B.contenders(board, 20)
    with Pool(NPROC) as p:
        res = p.map(one, targets, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs]); df.to_csv(f"/hutian/repo/results/baselines_{name}.csv.gz", index=False)
    print("wrote", len(df), flush=True)
