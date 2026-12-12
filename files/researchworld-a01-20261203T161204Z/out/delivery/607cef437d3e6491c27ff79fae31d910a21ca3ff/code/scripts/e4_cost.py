"""E4: cheapest rule under cost curves cost(x) = lam + x**p per targeted task (x in points).

Exact minimum-cost plans for the targets ranked 2..(1+--ntargets) by arithmetic mean, over a grid of (p, lam).
zmean is skipped for lam > 0 (the exact cost solver for unequal weights with set-up cost is not implemented).
python scripts/e4_cost.py --board helm --out results/e4_helm.csv
"""
import argparse, os, sys, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lbinvest.common import get_board, target_order
from lbinvest.rules import RULE_NAMES, zweights
from lbinvest.solve import solve, ceilings

G = {}


def work(job):
    m, rank = job
    S, w = G["S"], G["w"]
    U = ceilings(S, m, G["delta"], G["cap"])
    rows = []
    for p in G["ps"]:
        for lam in G["lams"]:
            for rule in G["rules"]:
                if rule == "zmean" and lam > 0:
                    continue
                pl = solve(S, m, rule, U, objective="cost", p=p, lam=lam, w=w)
                rows.append(dict(board=G["name"], target=G["models"][m], ref_rank=rank, rule=rule, p=p, lam=lam,
                                 feasible=bool(pl.feasible), cost=pl.cost if pl.feasible else np.nan,
                                 K=pl.k if pl.feasible else np.nan, V=pl.volume if pl.feasible else np.nan, status=pl.status))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--delta", type=float, default=1.0)
    ap.add_argument("--topn", type=int, default=200)
    ap.add_argument("--ntargets", type=int, default=9)
    ap.add_argument("--ps", default="1,1.5,2,3")
    ap.add_argument("--lams", default="0,1,5,20")
    ap.add_argument("--rules", default=",".join(RULE_NAMES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    b = get_board(a.board, a.topn)
    G.update(S=b.S, w=zweights(b.S), delta=a.delta, rules=a.rules.split(","), cap=b.scale_max, models=b.models, name=a.board,
             ps=[float(x) for x in a.ps.split(",")], lams=[float(x) for x in a.lams.split(",")])
    order = target_order(b.S)
    tg = [(int(order[r]), r + 1) for r in range(1, 1 + a.ntargets)]
    t0 = time.time()
    with Pool(a.procs) as p:
        res = p.map(work, tg, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    df.to_csv(a.out, index=False)
    print(a.board, len(tg), "targets", round(time.time() - t0), "s ->", a.out, flush=True)


if __name__ == "__main__":
    main()
