"""E5 (appendix): exact optimum vs naive developers.  A developer fixes an order of tasks and fully raises each task to its reach (s + B, cap 100) in turn
until the target is strictly first under the rule; the last task is raised only as far as needed (bisection).  Policies: random (mean over --perms permutations),
lowest-first (lowest own score, i.e. most headroom), gain-greedy (task whose full raise lifts the rule's aggregate rank-gap most, re-chosen each step).
Reports success, tasks touched, depth, and the ratio to the exact optimum (exact breadth/depth from the price solver at the same reach).
Usage: run_e5.py BOARD OUT_CSV [--targets 30] [--B 20,100] [--rules ...] [--perms 20]"""
import sys, os, argparse, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
from ltb import boards as BD, price as P
from ltb.rules import aggregate
ap = argparse.ArgumentParser(); ap.add_argument("board"); ap.add_argument("out"); ap.add_argument("--targets", type=int, default=30)
ap.add_argument("--B", default="20,100"); ap.add_argument("--rules", default="mean,median,min,borda,plurality"); ap.add_argument("--perms", type=int, default=20)
ap.add_argument("--nproc", type=int, default=2); args = ap.parse_args()
bd = {"helm": BD.load_helm, "olb6": BD.load_olb_main, "olb_fine": BD.load_olb_fine}[args.board](); S = bd.S; N, m = S.shape
order = np.argsort(-bd.official()); targets = [int(i) for i in order[:args.targets]]
def A_of(rule, X): return aggregate("lin", X, a=np.ones(m) / m) if rule == "mean" else aggregate(rule, X)
def first(rule, X, t): A = A_of(rule, X); return A[t] > np.delete(A, t).max()
def margin(rule, X, t): A = A_of(rule, X); return A[t] - np.delete(A, t).max()
def run_order(rule, t, reach, next_task):
    X = S.copy(); done = []
    while not first(rule, X, t):
        j = next_task(X, done)
        if j is None: return None
        old = X[t, j]; X[t, j] = reach[j]; done.append(j)
        if first(rule, X, t):
            lo, hi = old, reach[j]                                  # last task: least raise that suffices
            for _ in range(40):
                mid = 0.5 * (lo + hi); X[t, j] = mid
                if first(rule, X, t): hi = mid
                else: lo = mid
            X[t, j] = hi; break
    return len(done), float((X[t] - S[t]).sum())
def work(t):
    rows = []
    for rule in args.rules.split(","):
        if first(rule, S, t): continue
        a = np.ones(m) / m if rule == "mean" else None
        for B in [float(x) for x in args.B.split(",")]:
            reach = P.make_reach(S[t], B); ex = P.price(rule, S, t, reach, a=a)
            if not ex["feas"]: continue
            base = dict(target=bd.models[t], rule=rule, B=B, exact_k=ex["kstar"], exact_depth=ex["depth_min"])
            rng = np.random.default_rng([t, sum(map(ord, rule))]); res = []
            for _ in range(args.perms):
                perm = [j for j in rng.permutation(m) if reach[j] > S[t, j]]
                res.append(run_order(rule, t, reach, lambda X, done: next((j for j in perm if j not in done), None)))
            ok = [r for r in res if r is not None]
            rows.append(dict(base, policy="random", success=len(ok) / len(res), k=np.mean([r[0] for r in ok]) if ok else np.nan, depth=np.mean([r[1] for r in ok]) if ok else np.nan))
            low = [j for j in np.argsort(S[t]) if reach[j] > S[t, j]]
            r = run_order(rule, t, reach, lambda X, done: next((j for j in low if j not in done), None))
            rows.append(dict(base, policy="lowest-first", success=float(r is not None), k=r[0] if r else np.nan, depth=r[1] if r else np.nan))
            def greedy(X, done):
                best, bj = -np.inf, None
                for j in range(m):
                    if j in done or reach[j] <= X[t, j]: continue
                    Y = X.copy(); Y[t, j] = reach[j]; v = margin(rule, Y, t)
                    if v > best: best, bj = v, j
                return bj
            r = run_order(rule, t, reach, greedy)
            rows.append(dict(base, policy="gain-greedy", success=float(r is not None), k=r[0] if r else np.nan, depth=r[1] if r else np.nan))
    return rows
if __name__ == "__main__":
    t0 = time.time(); out = []
    with Pool(args.nproc) as pool:
        for i, r in enumerate(pool.imap_unordered(work, targets)): out += r; print(i, len(targets), round(time.time() - t0), flush=True)
    pd.DataFrame(out).to_csv(args.out, index=False); print("done")
