"""E1: every pairwise-order conclusion of a dataset slice -> z, n_eff, CI pass, attack sizes.

usage: e1_attacks.py DATASET [--seasons A:B] [--tie half|drop] [--B 300] [--procs 4] [--limit N]
DATASET in arena, mth, mtg, nba.  Output: results/e1_<dataset>_<tie>.csv (one row per item pair).
Seed: bootstrap seed 1000+slice index.  Strategies: g1 (greedy, refit every vote), g01 (batch =
10% of first-order votes still needed), n1 (one-step Newton order + bisection); each plan pruned;
then swap-refinement and a Frank-Wolfe continuous-relaxation search started from the best plan.
k = min over strategies (all refit-verified), kgreedy = min over the greedy-type ones, slack = (max-min)/min.
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from multiprocessing import Pool
import btlib as B, data, boot, attacks

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("--seasons", default=None)
ap.add_argument("--tie", default="half"); ap.add_argument("--B", type=int, default=300)
ap.add_argument("--procs", type=int, default=4); ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--budgets", default="delete,flip"); ap.add_argument("--out", default=None)
args = ap.parse_args()
BUDGETS = args.budgets.split(",")

_G = {}


def work(pair):
    P, b0 = _G["P"], _G["b0"]
    a, b, s = pair
    row = {}
    for bud in BUDGETS:
        r = attacks.best_attack(P, b0, a, b, bud, refine=True)
        row[f"k_{bud}"] = r["k"]; row[f"slack_{bud}"] = r["slack"]; row[f"kgreedy_{bud}"] = r["k_greedy"]
        for st, val in r["strat"].items(): row[f"k_{bud}_{st}"] = val
        row[f"amip_{bud}"] = B.amip_k(P, b0, a, b, bud)
    return s, row


def run_slice(v, label, seed, procs):
    P = v.problem(tie=args.tie); b0 = P.fit()
    iu, dl, se = P.all_deltas(b0)
    bet_c = boot.bootstrap_betas(v, P, args.B, seed, cluster=True, beta0=b0)
    bet_p = boot.bootstrap_betas(v, P, args.B, seed + 7, cluster=False, beta0=b0)
    lo_c, hi_c = boot.delta_ci(bet_c, P.d); lo_p, hi_p = boot.delta_ci(bet_p, P.d)
    d = P.d
    # direct votes per pair
    nd = np.zeros((d, d))
    for k in range(P.K):
        nd[P.I[k], P.J[k]] += P.C[k].sum(); nd[P.J[k], P.I[k]] += P.C[k].sum()
    order = []
    for s in range(len(dl)):
        a, b = iu[0][s], iu[1][s]
        if abs(dl[s]) < 1e-9: continue      # exactly tied pair: no order to reverse
        if dl[s] < 0: a, b = b, a
        order.append((int(a), int(b), s))
    if args.limit: order = order[: args.limit]
    _G["P"], _G["b0"] = P, b0
    if procs > 1:
        with Pool(procs) as pool: out = pool.map(work, order, chunksize=4)
    else:
        out = [work(o) for o in order]
    rows = []
    for (a, b, s), (_, row) in zip(order, out):
        sg = np.sign(dl[s]); lo, hi = (lo_c[s], hi_c[s]) if sg > 0 else (-hi_c[s], -lo_c[s])
        lop, hip = (lo_p[s], hi_p[s]) if sg > 0 else (-hi_p[s], -lo_p[s])
        r = dict(dataset=v.meta["name"], slice=label, tie=args.tie, a=v.items[a], b=v.items[b],
                 delta_elo=abs(dl[s]) * B.ELO, se_elo=se[s] * B.ELO, z=abs(dl[s]) / se[s],
                 n_eff=4 / se[s] ** 2, direct=nd[a, b], N=P.N, items=d,
                 ci_lo_cluster=lo * B.ELO, ci_hi_cluster=hi * B.ELO, pass_cluster=bool(lo > 0),
                 ci_lo_plain=lop * B.ELO, ci_hi_plain=hip * B.ELO, pass_plain=bool(lop > 0),
                 tie_rate=float((v.y == 2).mean()), a_idx=a, b_idx=b)
        r.update(row); rows.append(r)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    t0 = time.time(); frames = []
    if args.dataset == "nba":
        lo_, hi_ = (args.seasons or "1947:2015").split(":")
        seasons = data.nba_seasons(int(lo_), int(hi_))
        for n, (yr, v) in enumerate(sorted(seasons.items())):
            frames.append(run_slice(v, str(yr), 1000 + n, args.procs))
            print(yr, len(frames[-1]), "%.0fs" % (time.time() - t0), flush=True)
    else:
        v = {"arena": data.arena55k, "mth": data.mtbench_human, "mtg": data.mtbench_gpt4}[args.dataset]()
        frames.append(run_slice(v, args.dataset, 1000, args.procs))
    df = pd.concat(frames)
    out = args.out or os.path.join(os.path.dirname(__file__), "..", "..", "results", f"e1_{args.dataset}_{args.tie}.csv")
    df.to_csv(out, index=False)
    print("wrote", out, len(df), "%.0fs" % (time.time() - t0))
