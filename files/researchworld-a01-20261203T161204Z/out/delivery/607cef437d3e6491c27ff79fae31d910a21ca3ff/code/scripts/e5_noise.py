"""E5 (noise): score-noise floor and Monte-Carlo robustness of the requirements.

Each cell score is modelled as Binomial sampling noise around the reported value: se = sqrt(p(1-p)/N_items) (points),
N_items = evaluation items of the task (for the normalised OLL board this is a lower bound on the noise).
Parametric draws S* = clip(S + se*eps, 0, 100); for targets ranked 2..(1+--ntargets) by the unperturbed mean we record
  * whether the target is first under each rule on S* (noise already crowns it), and
  * the exact minimum breadth K and volume V on S* (re-solved), for every rule.
python scripts/e5_noise.py --board helm --draws 30 --out results/e5_noise_helm.csv
"""
import argparse, os, sys, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lbinvest.common import get_board, target_order, row_for
from lbinvest.rules import RULE_NAMES, zweights

G = {}


def work(job):
    m, rank = job
    S0, se = G["S"], G["se"]
    rows = []
    for d in range(G["draws"] + 1):
        rng = np.random.default_rng(G["seed"] + 100 * d + 7)
        S = S0 if d == 0 else np.clip(S0 + se * rng.standard_normal(S0.shape), 0.0, G["cap"])
        w = zweights(S)
        for rule in G["rules"]:
            r = row_for(S, m, rule, G["delta"], w, G["cap"])
            r.update(board=G["name"], target=G["models"][m], ref_rank=rank, draw=d, n=S.shape[1])
            rows.append(r)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--delta", type=float, default=1.0)
    ap.add_argument("--topn", type=int, default=200)
    ap.add_argument("--ntargets", type=int, default=9)
    ap.add_argument("--draws", type=int, default=30)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--rules", default=",".join(RULE_NAMES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    b = get_board(a.board, a.topn)
    p = np.clip(b.S / 100.0, 0.0, 1.0)
    se = 100.0 * np.sqrt(p * (1 - p) / b.n_items[None, :])
    G.update(S=b.S, se=se, delta=a.delta, rules=a.rules.split(","), cap=b.scale_max, models=b.models, name=a.board, draws=a.draws, seed=a.seed)
    order = target_order(b.S)
    tg = [(int(order[r]), r + 1) for r in range(1, 1 + a.ntargets)]
    t0 = time.time()
    with Pool(a.procs) as pool:
        res = pool.map(work, tg, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    df.to_csv(a.out, index=False)
    print(a.board, len(tg), "targets", round(time.time() - t0), "s ->", a.out, flush=True)


if __name__ == "__main__":
    main()
