"""E6: price of non-optimal investment. Heuristic plans vs the exact optimum of E1.

Heuristics (all respect the same ceilings U as the exact solvers):
  equal   : the same lift x on every task (capped at U) with the smallest x that wins (bisection)
  greedy  : lift tasks fully to their ceiling in order of decreasing headroom until the target wins, the last task
            lifted only as far as needed (bisection)
  random  : the same, tasks in a random order (median over --draws orders)
python scripts/e6_heuristics.py --board helm --delta 1 --out results/e6_helm_d1.csv
"""
import argparse, os, sys, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lbinvest.common import get_board, target_order
from lbinvest.rules import RULE_NAMES, zweights, is_first
from lbinvest.solve import ceilings

TOLX = 1e-9
G = {}


def wins(rule, S, m, y, w):
    S2 = S.copy()
    S2[m] = y
    return is_first(rule, S2, m, w=w)


def bisect_scale(f, iters=40):
    """smallest a in [0,1] with f(a) True (f monotone); None if f(1) is False."""
    if f(0.0):
        return 0.0
    if not f(1.0):
        return None
    lo, hi = 0.0, 1.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if f(mid) else (mid, hi)
    return hi


def stats(s, y):
    x = y - s
    return int((x > 1e-7).sum()), float(x.sum())


def equal_split(S, m, U, rule, w):
    s = S[m]
    h = U - s
    a = bisect_scale(lambda a: wins(rule, S, m, s + a * h, w))
    return None if a is None else s + a * h


def prefix_plan(S, m, U, rule, w, order):
    s = S[m]
    if wins(rule, S, m, s, w):
        return s.copy()
    y = s.copy()
    for t in order:
        y_full = y.copy()
        y_full[t] = U[t]
        if wins(rule, S, m, y_full, w):
            a = bisect_scale(lambda a: wins(rule, S, m, np.where(np.arange(len(s)) == t, y[t] + a * (U[t] - y[t]), y), w))
            y[t] = y[t] + a * (U[t] - y[t])
            return y
        y = y_full
    return None


def work(args):
    m, rank = args
    S, w, U_delta, rules = G["S"], G["w"], G["delta"], G["rules"]
    U = ceilings(S, m, U_delta, G["cap"])
    s = S[m]
    rng = np.random.default_rng(1000 + m)
    rows = []
    for rule in rules:
        res = {}
        res["equal"] = equal_split(S, m, U, rule, w)
        res["greedy"] = prefix_plan(S, m, U, rule, w, np.argsort(-(U - s), kind="stable"))
        rd = [prefix_plan(S, m, U, rule, w, rng.permutation(S.shape[1])) for _ in range(G["draws"])]
        for name, y in res.items():
            if y is None:
                rows.append(dict(rule=rule, heur=name, feasible=False, K=np.nan, V=np.nan))
            else:
                k, v = stats(s, y)
                rows.append(dict(rule=rule, heur=name, feasible=True, K=k, V=v))
        rdk = [stats(s, y) for y in rd if y is not None]
        if rdk:
            rows.append(dict(rule=rule, heur="random", feasible=True, K=float(np.median([a for a, _ in rdk])), V=float(np.median([b for _, b in rdk]))))
        else:
            rows.append(dict(rule=rule, heur="random", feasible=False, K=np.nan, V=np.nan))
    for r in rows:
        r.update(target=G["models"][m], ref_rank=rank, board=G["name"], n=S.shape[1], delta=U_delta)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--delta", type=float, default=1.0)
    ap.add_argument("--topn", type=int, default=200)
    ap.add_argument("--max-rank", type=int, default=10**9)
    ap.add_argument("--draws", type=int, default=20)
    ap.add_argument("--rules", default=",".join(RULE_NAMES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    b = get_board(a.board, a.topn)
    G.update(S=b.S, w=zweights(b.S), delta=a.delta, rules=a.rules.split(","), cap=b.scale_max, models=b.models, name=a.board, draws=a.draws)
    order = target_order(b.S)
    tg = [(int(m), r + 1) for r, m in enumerate(order) if 1 <= r < a.max_rank]
    t0 = time.time()
    with Pool(a.procs) as p:
        res = p.map(work, tg, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    df.to_csv(a.out, index=False)
    print(a.board, len(tg), "targets", round(time.time() - t0), "s ->", a.out, flush=True)


if __name__ == "__main__":
    main()
