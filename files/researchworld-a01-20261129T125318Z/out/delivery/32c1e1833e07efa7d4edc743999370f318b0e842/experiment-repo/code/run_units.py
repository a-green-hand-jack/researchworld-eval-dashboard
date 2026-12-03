"""Depth (price of first place) under other price schedules, top-30 targets.
   python code/run_units.py <dataset> <N> <clean 0|1> <out.csv>
Units: pts (sum of increases), sig (increase / sigma_j, sigma over the full board), head (increase / (1 - x_tj)), and the convex
versions pts2, sig2, head2 (price (d/s_j)^2).  Caps: top-1 and the board's R1 budget B (helm 0.1, ollfine 0.05, ollbbh24 0.2, oll6raw 0.05)."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, invest_ext as E, datasets
from run_grid import rules_for

UNITS = ["pts", "sig", "head", "pts2", "sig2", "head2"]
RULES = ["min", "geo", "mean", "q25", "median", "q75", "borda", "plurality", "copeland"]
BREL = {"helm57": 0.1, "ollfine": 0.05, "ollbbh24": 0.2, "oll6raw": 0.05}

def main(ds, N, clean, out):
    N = None if N == "all" else int(N)
    full = datasets.load(ds, None, clean=clean == "1"); sig = np.maximum(full.values.std(0, ddof=1), 1e-6)
    df = full.iloc[:N] if N else full; X = df.values; n, m = X.shape
    rules = {k: v for k, v in rules_for(m).items() if k in RULES}
    rows = []; t0 = time.time()
    for cap in [("top", 1), ("rel", BREL[ds])]:
        for t in range(1, 31):
            for rname, rule in rules.items():
                for unit in UNITS:
                    s, gam = E.schedule(X, t, unit, sig)
                    try: v = E.depth_w(X, t, rule, cap, s, gam); st = "ok" if np.isfinite(v) else "infeasible"
                    except I.SolverLimit: v, st = np.nan, "limit"
                    rows.append(dict(dataset=ds, N=n, m=m, cap=str(cap), target=df.index[t], rank_mean=t + 1, rule=rname, unit=unit,
                                     price=v if np.isfinite(v) else np.nan, status=st))
            print(cap, "target", t, round(time.time() - t0), "s", flush=True)
            pd.DataFrame(rows).to_csv(out, index=False)
    pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:5])
