"""Breadth-depth frontier C(k): least total points when at most k tasks may be raised, k = 0..m.
   python code/run_frontier.py <dataset> <N> <clean 0|1> <out.csv> [rule,rule,...]   (optional subset of rules, e.g. geo, to rerun and merge)
Targets: the runner-up (rank 2 by the mean rule) and the rank-16 model (middle of the 30 targets), fixed by this rule.
Caps ('top', 1) and ('rel', 0.1).  Rules: mean, geo, min, median, q75, borda, plurality, copeland.
status: ok | infeasible (no plan with k tasks) | limit (MILP time limit, not proven).  Once C(k) equals the unconstrained depth it is
constant for larger k (C is non-increasing); those rows are filled with the same value and marked `plateau` = True.
method: closed form (mean, min, median, q75), MILP exact (borda, plurality, copeland), grid-MILP task set + exact water-filling + swap search (geo)."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, invest_ext as E, datasets
from run_grid import rules_for

RULES = ["mean", "geo", "min", "median", "q75", "borda", "plurality", "copeland"]
METHOD = {"mean": "closed form", "min": "closed form", "median": "closed form", "q75": "closed form", "geo": "grid MILP + water-filling + swaps",
          "borda": "MILP exact", "plurality": "MILP exact", "copeland": "MILP exact"}

def main(ds, N, clean, out, only=None):
    rules_sel = only.split(",") if only else RULES
    N = None if N == "all" else int(N)
    df = datasets.load(ds, None, clean=clean == "1"); df = df.iloc[:N] if N else df
    X = df.values; n, m = X.shape; rules = {k: v for k, v in rules_for(m).items() if k in rules_sel}
    rows = []; t0 = time.time()
    for cap in [("top", 1), ("rel", 0.1)]:
        for t in (1, 15):
            for rname in rules_sel:
                rule = rules[rname]
                dinf = I.depth(X, t, rule, cap); kstar = I.breadth(X, t, rule, cap)
                plateau = False; last = None
                for k in range(0, m + 1):
                    if plateau: v, st = last, "ok"
                    elif k == 0: v, st = (0.0, "ok") if np.isfinite(dinf) and dinf == 0 else (np.nan, "infeasible")
                    elif not np.isfinite(kstar) or k < kstar: v, st = np.nan, "infeasible"
                    else:
                        try:
                            v = E.depth_atmost_k(X, t, rule, cap, k); st = "ok" if np.isfinite(v) else "infeasible"
                            if st == "infeasible": v = np.nan
                        except I.SolverLimit: v, st = np.nan, "limit"
                    if st == "ok" and np.isfinite(dinf) and v <= dinf * (1 + 1e-6) + 1e-12 and not plateau: plateau = True; last = v; pl_row = True
                    else: pl_row = plateau
                    rows.append(dict(dataset=ds, N=n, m=m, target=df.index[t], rank_mean=t + 1, cap=str(cap), rule=rname, k=k,
                                     depth=v, status=st, plateau=pl_row, unconstrained_depth=dinf if np.isfinite(dinf) else np.nan,
                                     kstar=kstar if np.isfinite(kstar) else np.nan, method=METHOD[rname]))
                print(cap, df.index[t][:30], rname, "k*", kstar, "D", round(dinf, 5), round(time.time() - t0), "s", flush=True)
                pd.DataFrame(rows).to_csv(out, index=False)
    pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:6])
