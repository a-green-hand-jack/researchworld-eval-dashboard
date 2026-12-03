"""N control for R1 (post hoc): is the board difference in R1 a matter of the number of models N or of the number of tasks m?
usage: run_nsub.py BOARD(m6raw|m39) N draw OUT.csv [CS=1,1.5,2,3,5]
Random model subsample of size N of the full OLLB board (N=full is the R1 run itself): the 30 R1 target models (results/r1_<board>*.csv) are always kept, the other N-30 models
are drawn at random (rng [SEED, N, draw]); the sigma of every task, the B* of the mean family, the budgets b = c * median B* and every price are recomputed on the subsample.
Same rules as R1 (mean family, median, plurality, copeland), breadth objective only; columns as in run_r1.py plus N, draw."""
import sys, os, glob, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from lbprice import solvers as SV
from lbprice.e2 import sigma_bstar
from lbprice.boards import load_ollb
name, N, draw, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CS = tuple(float(x) for x in (sys.argv[5] if len(sys.argv) > 5 else "1,1.5,2,3,5").split(","))
SEED = 20260201
b = load_ollb(name); S0 = b["S"]; wh = b.get("w_h")
targets = sorted(pd.concat([pd.read_csv(f) for f in glob.glob(f"results/r1_{name}*.csv")]).target.unique())
rng = np.random.default_rng([SEED, N, draw, 0 if name == "m6raw" else 1])
others = np.setdiff1d(np.arange(len(S0)), targets)
keep = np.sort(np.concatenate([targets, rng.choice(others, N - len(targets), replace=False)])) if N < len(S0) else np.arange(len(S0))
S = S0[keep]; tgt = [int(np.flatnonzero(keep == t)[0]) for t in targets]
sig = S.std(axis=0); m = S.shape[1]
meanfam = ["mean", "zmean"] if name != "m39" else ["meanh", "zmean"]
rules = meanfam + ["median", "plurality", "copeland"]
kw0 = dict(ceil=100.0, kappa=1.0 / sig, gamma=1, sigma=sig, time_limit=30.0)
def rr(rule): return ("mean", wh) if rule == "meanh" else (rule, None)
t0 = time.time()
Bs = {}
for t in tgt:
    for rule in meanfam:
        r, w = rr(rule); Bs[t, rule] = sigma_bstar(r, S, t, sig, 100.0, 30.0, w=w)
medB = float(np.nanmedian([np.nan if np.isinf(np.median([Bs[t, r] for r in meanfam])) else np.median([Bs[t, r] for r in meanfam]) for t in tgt]))
print("medB*", medB, round(time.time() - t0), flush=True)
from lbprice import rules as R
rows = []
for t, tfull in zip(tgt, targets):
    for rule in rules:
        r, w = rr(rule)
        A = R.scores(S, r, kw_cache=False, **({"sigma": sig} if r == "zmean" else ({"w": w} if w is not None else {})))
        gap0 = float(np.delete(A, t).max() - A[t])
        for c in CS:
            p = SV.price(r, S, t, c * medB * sig, objective="breadth", **dict(kw0, w=w))
            rows.append(dict(board=name, N=N, draw=draw, target=int(tfull), rule=rule, c=c, b_sigma=c * medB, med_Bstar_meanfam=medB, Bstar=Bs.get((t, rule), np.nan), objective="breadth", feasible=p["feasible"],
                             k=p["breadth"] if p["feasible"] else np.nan, m=m, gap0=gap0, mip_gap=p["mip_gap"], verified=p["verified"]))
    print(name, N, draw, tfull, len(rows), round(time.time() - t0), flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print("done", len(rows), round(time.time() - t0))
