"""E3: breadth-depth frontiers D(k) = least depth with at most k boosted tasks, per (target, rule, B).
Usage: run_e3.py BOARD OUT_CSV [--targets top30] [--B 20,100] [--rules ...] [--ks 1,2,3,4,6,8,12,16,24,32,48,all] [--nproc 2] [--restrict 0]
D(k) = inf when no capped plan with at most k tasks makes the target strictly first."""
import sys, os, argparse, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
from ltb import boards as BD, price as P

ap = argparse.ArgumentParser(); ap.add_argument("board"); ap.add_argument("out"); ap.add_argument("--targets", default="top30")
ap.add_argument("--B", default="20,100"); ap.add_argument("--rules", default="mean,median,min,borda,plurality,copeland")
ap.add_argument("--ks", default="1,2,3,4,6,8,12,16,24,32,48"); ap.add_argument("--nproc", type=int, default=2); ap.add_argument("--exclude", type=int, default=1)
args = ap.parse_args()
bd = {"helm": lambda: BD.load_helm(), "olb6": lambda: BD.load_olb_main(exclude=bool(args.exclude)),
      "olb_fine": lambda: BD.load_olb_fine(exclude=bool(args.exclude))}[args.board]()
S = bd.S; N, m = S.shape; order = np.argsort(-bd.official()); targets = [int(i) for i in order[:int(args.targets.replace("top", ""))]]
ks = sorted({min(int(k), m) if k != "all" else m for k in args.ks.split(",")} | {m}); Bs = [float(x) for x in args.B.split(",")]

def work(t):
    rows = []
    for rule in args.rules.split(","):
        a = np.ones(m) / m if rule == "mean" else None
        for B in Bs:
            D = P.frontier(rule, S, t, P.make_reach(S[t], B), ks, a=a)
            rows += [dict(board=bd.name, target=bd.models[t], tid=t, rule=rule, B=B, k=k, depth=d) for k, d in zip(ks, D)]
    return rows

if __name__ == "__main__":
    t0 = time.time(); out = []
    with Pool(args.nproc) as pool:
        for i, r in enumerate(pool.imap_unordered(work, targets)): out += r; print(i, len(targets), round(time.time() - t0), flush=True)
    pd.DataFrame(out).to_csv(args.out, index=False); print("done")
