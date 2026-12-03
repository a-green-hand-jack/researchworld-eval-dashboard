"""R1 data: breadth K at the common per-task budget B0 = median B* of the mean family (mean, z-mean, geometric), per board.
Usage: run_r1.py BOARD OUTDIR  (needs results/e1 files of the mean family).  Multipliers of B0: 0.5 .. 8 and inf (free caps).
Writes OUTDIR/r1_<board>.csv  (target, rule, mult, B0, K, status)."""
import sys, os, time, math
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv

board_name, outdir = sys.argv[1], sys.argv[2]
MODE = os.environ.get("MODE", "own")          # own: all other models are rivals; common: the fixed incumbent set (top-10 HELM / top-30 OLB by the official rule) plus the target
E1 = os.environ.get("E1DIR", outdir.replace("r1", "e1") if "r1" in outdir else "/hutian/repo/results/e1")
RULES = ["mean", "zmean", "geo", "median", "min", "plural", "borda", "copeland"]
MULT = [0.5, 1.0, 2.0, 4.0, 8.0, math.inf]          # multiples of B0; inf = free (each task up to the score ceiling 1)
os.makedirs(outdir, exist_ok=True)

if board_name == "helm": Bd = boards.helm()
elif board_name == "olb_sub": Bd = boards.olb_sub()
else:
    Bd = boards.olb(board_name != "olb_raw"); Bd = boards.restrict(Bd, Bd["eligible"])
S = Bd["S"]; order = np.argsort(-Bd["official"], kind="stable"); targets = order[:30]

bs = []
for r in ("mean", "zmean", "geo"):
    d = pd.read_csv(f"{E1}/e1_{board_name}_{r}_{MODE}.csv"); d = d[(d.official_rank > 1) & (d.official_rank <= 30)]
    if MODE == "common" and board_name == "helm": d = d[d.official_rank > 10]
    bs += list(d.Bstar[np.isfinite(d.Bstar)])
B0 = float(np.median(bs))

INCUMB = order[:10] if board_name == "helm" else order[:30]

def one(a):
    name, t, mult = a
    rule, w = prices.rule_spec(name, S)
    t0 = time.time()
    if MODE == "common":
        idx = np.r_[[i for i in INCUMB if i != t], t].astype(int); Sx, tx = S[idx], len(idx) - 1
    else: Sx, tx = S, t
    u = prices.ceilings(Sx, tx, 100.0 if mult == math.inf else B0 * mult)
    k, st = iv.invest(Sx, tx, u, rule, "K", w, 120)
    return dict(board=board_name, rule=name, target=Bd["models"][t], target_idx=int(t), official_rank=int(np.flatnonzero(order == t)[0]) + 1,
                mult=mult, B0=B0, K=k, status=st, mode=MODE, secs=time.time() - t0)

if __name__ == "__main__":
    print(board_name, "B0 =", B0, flush=True)
    jobs = [(r, int(t), m) for r in RULES for m in MULT for t in targets if not (MODE == "common" and board_name == "helm" and t in INCUMB)]
    with Pool(int(os.environ.get("NPROC", 2))) as p:
        rows = p.map(one, jobs, chunksize=1)
    pd.DataFrame(rows).to_csv(f"{outdir}/r1_{board_name}{'' if MODE == 'own' else '_common'}.csv", index=False)
    print("done")
