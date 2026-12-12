"""R5 unit table: minimal budget B* under three budget units. points: reach = s + B; sigma: reach = s + B*sigma_j (sigma over models of task j);
headroom: reach = s + B*(100-s_target_j) (B in [0,1] = fraction of the headroom).  Usage: run_units.py BOARD OUT_CSV [--targets top30] [--rules ...]"""
import sys, os, argparse, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
from ltb import boards as BD, price as P
from ltb.rules import aggregate

ap = argparse.ArgumentParser(); ap.add_argument("board"); ap.add_argument("out"); ap.add_argument("--targets", default="top30")
ap.add_argument("--rules", default="mean,median,min,borda,plurality,copeland"); ap.add_argument("--nproc", type=int, default=2)
args = ap.parse_args()
bd = {"helm": lambda: BD.load_helm(), "olb6": lambda: BD.load_olb_main(), "olb_fine": lambda: BD.load_olb_fine()}[args.board]()
S = bd.S; N, m = S.shape; sig = S.std(0); order = np.argsort(-bd.official()); targets = [int(i) for i in order[:int(args.targets.replace("top", ""))]]

def work(t):
    rows = []
    for rule in args.rules.split(","):
        a = np.ones(m) / m if rule == "mean" else None
        for unit, scale in [("points", None), ("sigma", sig), ("headroom", np.maximum(100.0 - S[t], 1e-9))]:
            b = P.bstar(rule, S, t, a=a, scale=scale, tol=0.002 if unit != "points" else 0.01)
            rows.append(dict(board=bd.name, target=bd.models[t], tid=t, rule=rule, unit=unit, bstar=b))
    return rows

if __name__ == "__main__":
    t0 = time.time(); out = []
    with Pool(args.nproc) as pool:
        for i, r in enumerate(pool.imap_unordered(work, targets)): out += r; print(i, len(targets), round(time.time() - t0), flush=True)
    pd.DataFrame(out).to_csv(args.out, index=False); print("done")
