"""E1: minimum breadth K* and volume V* to take first place, per target model and rule.

python scripts/e1_requirements.py --board helm --delta 1 --out results/e1_helm_d1.csv [--max-rank 100]
"""
import argparse, os, sys, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lbinvest.common import get_board, target_order, row_for
from lbinvest.rules import RULE_NAMES, zweights

G = {}


def work(args):
    m, rank = args
    S, w, delta, rules, cap = G["S"], G["w"], G["delta"], G["rules"], G["cap"]
    rows = []
    for rule in rules:
        r = row_for(S, m, rule, delta, w, cap)
        r.update(target=G["models"][m], ref_rank=rank, board=G["name"], n=S.shape[1], M=S.shape[0], delta=delta)
        rows.append(r)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--delta", type=float, default=1.0)
    ap.add_argument("--topn", type=int, default=200)
    ap.add_argument("--max-rank", type=int, default=10**9)
    ap.add_argument("--rules", default=",".join(RULE_NAMES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    b = get_board(a.board, a.topn)
    G.update(S=b.S, w=zweights(b.S), delta=a.delta, rules=a.rules.split(","), cap=b.scale_max, models=b.models, name=a.board)
    order = target_order(b.S)
    tg = [(int(m), r + 1) for r, m in enumerate(order) if 1 <= r < a.max_rank]
    t0 = time.time()
    with Pool(a.procs) as p:
        res = p.map(work, tg, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    df.to_csv(a.out, index=False)
    print(a.board, len(tg), "targets", round(time.time() - t0), "s ->", a.out)


if __name__ == "__main__":
    main()
