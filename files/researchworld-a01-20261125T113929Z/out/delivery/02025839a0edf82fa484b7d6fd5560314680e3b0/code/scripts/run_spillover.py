"""H5 spillover grid (OLL). Usage: run_spillover.py <shard> <nshards> [--ntop 30] [--stage card|ord]
card: official (weighted mean), mean, median, q_top, q_low with empirical coupling B scaled by lam in {0.25, 0.5, 1} (off-diagonal), gamma in {1, 2}, r=1.
ord:  Borda/Copeland upper bound from the uncoupled optimum in results/raw/main_oll_s*.pkl (needs the main grid)."""
import argparse, glob, os, pickle, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data, plausibility as P, spillover as SP, solvers as V
from src.arena import Arena

ap = argparse.ArgumentParser()
ap.add_argument("shard", type=int); ap.add_argument("nshards", type=int)
ap.add_argument("--ntop", type=int, default=30); ap.add_argument("--stage", default="card")
ap.add_argument("--gammas", default="1,2"); ap.add_argument("--lams", default="0.25,0.5,1")
a = ap.parse_args()
b = data.load_oll_leaf(); ar = Arena(b)
G = P.gains(b, P.gain_pairs(b)); B1, _ = P.coupling(G)
w = np.array(ar.w)
tg = [int(t) for t in ar.order[:a.ntop]]
tg = [t for i, t in enumerate(tg) if i % a.nshards == a.shard]
RULES = {"official": ("wm", tuple(w)), "mean": ("pm", 1), "median": ("q", ar.kmed), "q_top": ("q", int(np.ceil(ar.n / 4))),
         "q_low": ("q", int(np.ceil(3 * ar.n / 4)))}
D = {}
if a.stage == "ord":
    for f in glob.glob("results/raw/main_oll_s*.pkl"):
        D.update(pickle.load(open(f, "rb")))
rows = []
t0 = time.time()
for i, t in enumerate(tg):
    for g in [float(x) for x in a.gammas.split(",")]:
        inst = ar.inst(t, g, "score", 1)
        for lam in [float(x) for x in a.lams.split(",")]:
            B = lam * B1 + (1 - lam) * np.eye(ar.n)
            names = list(RULES) if a.stage == "card" else ["borda", "copeland"]
            for nm in names:
                if a.stage == "card":
                    rule = RULES[nm]
                    if rule[0] == "wm" or rule == ("pm", 1):
                        ww = w if rule[0] == "wm" else np.full(ar.n, 1.0 / ar.n)
                        res = SP.solve_mean_coupled(inst, B, ww)
                    else:
                        res = SP.solve_kth_coupled(inst, B, rule[1])
                    unc = V.solve(inst, rule)["cost"]
                    ok, rk = SP.verify_coupled(inst, B, rule, res["delta"]) if np.isfinite(res["cost"]) else (True, None)
                else:
                    key = (t, nm, g, "score", 1)
                    if key not in D:
                        continue
                    xs = inst.s + D[key].astype(float)
                    res = SP.lift_to_cover(inst, B, xs)
                    unc = float(np.sum((D[key] / inst.sigma) ** g))
                    ok, rk = SP.verify_coupled(inst, B, (nm,), res["delta"]) if np.isfinite(res["cost"]) else (True, None)
                rows.append(dict(target=t, rule=nm, gamma=g, lam=lam, cost_coupled=res["cost"], cost_lo=res["lo"], cost_uncoupled=unc,
                                 verified=bool(ok), rank_after=rk, touched=int(np.sum(res["delta"] > 1e-6)), stage=a.stage,
                                 status_rank=int(ar.status_rank[t])))
    print(f"{os.environ.get('PROGRESS_PREFIX', 'PROGRESS')} spill {a.stage} shard {a.shard}: {i+1}/{len(tg)} {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_parquet(f"results/raw/spill{a.stage}_oll_s{a.shard}.parquet")
