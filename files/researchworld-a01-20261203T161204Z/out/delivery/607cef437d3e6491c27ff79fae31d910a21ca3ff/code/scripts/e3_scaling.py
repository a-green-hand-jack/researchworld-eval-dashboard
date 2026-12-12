"""E3: requirement vs number of tasks n (random task subsets) and task-bootstrap intervals at full n.

For each draw, a task subset (without replacement for --sizes, with replacement at full n for --boot draws) is
selected, targets are the models ranked 2..(1+--ntargets) by that subset's arithmetic mean, and every rule's exact
minimum breadth and volume are solved.
python scripts/e3_scaling.py --board helm --sizes 6,10,20,30,40 --draws 10 --boot 20 --out results/e3_helm.csv
"""
import argparse, os, sys, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lbinvest.common import get_board, row_for
from lbinvest.rules import RULE_NAMES, zweights

G = {}


def work(job):
    kind, size, d, seed = job
    S0 = G["S"]
    rng = np.random.default_rng(seed)
    n0 = S0.shape[1]
    cols = rng.choice(n0, size=size, replace=(kind == "boot"))
    S = S0[:, cols]
    w = zweights(S)
    order = np.argsort(-S.mean(axis=1), kind="stable")
    rows = []
    for r in range(1, 1 + G["ntargets"]):
        m = int(order[r])
        for rule in G["rules"]:
            row = row_for(S, m, rule, G["delta"], w, G["cap"])
            row.update(kind=kind, n=size, draw=d, ref_rank=r + 1, board=G["name"], target=G["models"][m])
            rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--delta", type=float, default=1.0)
    ap.add_argument("--topn", type=int, default=200)
    ap.add_argument("--sizes", required=True)
    ap.add_argument("--draws", type=int, default=10)
    ap.add_argument("--boot", type=int, default=20)
    ap.add_argument("--ntargets", type=int, default=9)
    ap.add_argument("--rules", default=",".join(RULE_NAMES))
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    b = get_board(a.board, a.topn)
    G.update(S=b.S, delta=a.delta, rules=a.rules.split(","), cap=b.scale_max, models=b.models, name=a.board, ntargets=a.ntargets)
    jobs = [("sub", int(s), d, a.seed + 1000 * int(s) + d) for s in a.sizes.split(",") for d in range(a.draws)]
    jobs += [("boot", b.n, d, a.seed + 77 + d) for d in range(a.boot)]
    jobs.append(("sub", b.n, 0, a.seed))  # full board
    t0 = time.time()
    with Pool(a.procs) as p:
        res = p.map(work, jobs, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    df.to_csv(a.out, index=False)
    print(a.board, len(jobs), "task draws", round(time.time() - t0), "s ->", a.out, flush=True)


if __name__ == "__main__":
    main()
