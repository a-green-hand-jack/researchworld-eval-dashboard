"""E5: exact optimum vs greedy vs naive developers.  For every target (official ranks 2..30) and rule, at per-task cap B (points; 'free' = cap up to score 1):
  exact     fewest tasks (K) and least total points (depth) from the exact solvers (separate optima)
  greedy    repeatedly raise (to the cap) the task that most increases the target's aggregate minus the best rival's aggregate under the rule; the last task is trimmed by bisection
  hardest   tasks in order of largest deficit to the best rival on that task, each raised to the cap, last trimmed
  random    random task order (20 orders; mean K and depth over feasible orders and the share that reach first), each raised to the cap, last trimmed
  uniform   the same boost on every task (depth_uniform of the E1 columns; K = m)
Usage: run_e5.py BOARD OUTDIR   Seed 20261129."""
import sys, os, math, time
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv

board_name, outdir = sys.argv[1], sys.argv[2]; os.makedirs(outdir, exist_ok=True)
RULES = os.environ.get("RULES", "mean,zmean,median,min,plural,borda,copeland").split(",")
CAPS = [10.0, math.inf]
if board_name == "helm": Bd = boards.helm()
elif board_name == "olb_sub": Bd = boards.olb_sub()
else: Bd = boards.olb(True); Bd = boards.restrict(Bd, Bd["eligible"])
S = Bd["S"]; order = np.argsort(-Bd["official"], kind="stable"); targets = order[1:30]; NPERM = 20

def margin(S2, t, rule, w):
    v = iv.scores(S2, rule, w); return v[t] - np.delete(v, t).max()

def run_order(S, t, rule, w, ordr, ceil):
    """raise tasks in `ordr` to their ceiling until t is first; trim the last one.  returns (K, depth) or (inf, inf)"""
    S2 = S.copy(); used = 0.0
    for n, j in enumerate(ordr):
        if ceil[j] <= S[t, j] + 1e-12: continue
        old = S2[t, j]; S2[t, j] = ceil[j]
        if iv.is_first(S2, t, rule, w):
            lo, hi = old, ceil[j]
            for _ in range(40):
                mid = 0.5 * (lo + hi); S2[t, j] = mid
                if iv.is_first(S2, t, rule, w): hi = mid
                else: lo = mid
            S2[t, j] = hi
            return n + 1, float(100 * (S2[t] - S[t]).sum())
    return math.inf, math.inf

def greedy_order(S, t, rule, w, ceil):
    S2 = S.copy(); left = [j for j in range(S.shape[1]) if ceil[j] > S[t, j] + 1e-12]; ordr = []
    while left:
        best, bj = -math.inf, None
        for j in left:
            old = S2[t, j]; S2[t, j] = ceil[j]; g = margin(S2, t, rule, w); S2[t, j] = old
            if g > best + 1e-12: best, bj = g, j
        S2[t, bj] = ceil[bj]; ordr.append(bj); left.remove(bj)
        if iv.is_first(S2, t, rule, w): break
    return ordr

def one(a):
    name, t, B = a
    rule, w = prices.rule_spec(name, S); t0 = time.time()
    ceil = prices.ceilings(S, t, 100.0 if math.isinf(B) else B)
    Kx, st = iv.invest(S, t, ceil, rule, "K", w, 120)
    Dx = 100 * iv.invest(S, t, ceil, rule, "B", w, 120)[0] if math.isfinite(Kx) and name != "borda_x" else math.inf
    row = dict(board=board_name, rule=name, target=Bd["models"][t], official_rank=int(np.flatnonzero(order == t)[0]) + 1, B=B, K_exact=Kx, depth_exact=Dx, status=st)
    if iv.is_first(S, t, rule, w): row.update(K_greedy=0, depth_greedy=0, K_hardest=0, depth_hardest=0, K_random=0, depth_random=0, share_random_first=1.0); return row
    go = greedy_order(S, t, rule, w, ceil)
    row["K_greedy"], row["depth_greedy"] = run_order(S, t, rule, w, go, ceil)
    if math.isfinite(row["K_greedy"]):      # least points on the tasks the greedy developer chose (exact solver restricted to them)
        keep = go[:int(row["K_greedy"])]; u2 = S[t].copy(); u2[keep] = ceil[keep]
        row["depth_greedy_opt"] = 100 * iv.invest(S, t, u2, rule, "B", w, 120)[0]
    rivalmax = np.delete(S, t, axis=0).max(0); hard = np.argsort(-(rivalmax - S[t]), kind="stable")
    row["K_hardest"], row["depth_hardest"] = run_order(S, t, rule, w, hard, ceil)
    rng = np.random.default_rng(20261129 + int(t)); res = [run_order(S, t, rule, w, rng.permutation(S.shape[1]), ceil) for _ in range(NPERM)]
    ok = [r for r in res if math.isfinite(r[0])]
    row["share_random_first"] = len(ok) / NPERM
    row["K_random"] = float(np.mean([r[0] for r in ok])) if ok else math.inf; row["depth_random"] = float(np.mean([r[1] for r in ok])) if ok else math.inf
    row["secs"] = time.time() - t0
    return row

if __name__ == "__main__":
    jobs = [(r, int(t), B) for r in RULES for B in CAPS for t in targets]
    print(board_name, len(jobs), "jobs", flush=True)
    with Pool(int(os.environ.get("NPROC", 2))) as p: rows = p.map(one, jobs, chunksize=1)
    pd.DataFrame(rows).to_csv(f"{outdir}/e5_{board_name}.csv", index=False); print("done")
