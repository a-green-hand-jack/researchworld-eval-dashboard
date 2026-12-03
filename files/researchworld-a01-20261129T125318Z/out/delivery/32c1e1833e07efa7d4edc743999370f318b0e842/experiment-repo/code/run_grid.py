"""Grid of minimal-investment solves.  Usage:
   python code/run_grid.py <dataset> <N> <targets: all|topK> <capset: full|core> <depth: 0|1> <out.csv> [score|all] [clean 0|1]
('score' restricts to score rules, needed for N too large for the pairwise rank rules)
For every cap x rule x target: breadth k* (tasks) and optionally depth (score points)."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets

CAPS_FULL = [("top", 1), ("top", 3), ("top", 10), ("rel", .02), ("rel", .05), ("rel", .1), ("rel", .2), ("rel", .4), ("abs",)]
CAPS_CORE = [("top", 1), ("rel", .1), ("abs",)]

def rules_for(m):
    r = {"min": ("pmean", -np.inf), "harmonic": ("pmean", -1), "geo": ("pmean", 0), "mean": ("pmean", 1),
         "quad": ("pmean", 2), "max": ("pmean", np.inf),
         "q25": ("kth", int(np.ceil(0.75 * m))), "median": ("kth", (m + 1) // 2), "q75": ("kth", int(np.ceil(0.25 * m)))}
    for k in I.RANK_RULES: r[k] = k
    return r

def rank_under(a, t):
    return int((a > a[t] + 1e-12).sum()) + 1

def main(ds, N, tg, capset, with_depth, out, only="all", clean="0"):
    N = None if N == "all" else int(N)
    df = datasets.load(ds, N, clean=clean == "1"); X = df.values; n, m = X.shape
    rules = rules_for(m)
    if only == "score": rules = {k: v for k, v in rules.items() if k not in I.RANK_RULES}
    caps = CAPS_FULL if capset == "full" else CAPS_CORE
    base = {k: I.aggregate(X, r) for k, r in rules.items()}
    targets = range(1, n) if tg == "all" else range(1, min(n, int(tg[3:]) + 1))   # rows sorted by mean score
    rows = []; t0 = time.time()
    for cap in caps:
        for rname, rule in rules.items():
            print("  ", cap, rname, round(time.time() - t0), "s", flush=True)
            for t in targets:
                try: b = I.breadth(X, t, rule, cap)
                except I.SolverLimit: b = np.nan
                row = dict(dataset=ds, N=n, m=m, cap=str(cap), rule=rname, target=df.index[t], rank_mean=t + 1,
                           rank_rule=rank_under(base[rname], t), breadth=np.nan if np.isnan(b) or np.isinf(b) else int(round(b)),
                           breadth_status="limit" if np.isnan(b) else ("infeasible" if np.isinf(b) else "ok"))
                if with_depth == "1":
                    if rule == ("pmean", 2): d = np.nan                      # depth for p>1 not implemented
                    else:
                        try: d = I.depth(X, t, rule, cap)
                        except I.SolverLimit: d = np.nan
                    row["depth"] = np.nan if (d is None or np.isnan(d) or np.isinf(d)) else d
                    row["depth_status"] = "limit" if (d is not None and np.isnan(d) and rule != ("pmean", 2)) else ("na" if rule == ("pmean", 2) else "infeasible" if (d is None or np.isinf(d)) else "ok")
                rows.append(row)
        print(ds, n, cap, "done", round(time.time() - t0), "s", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)
    pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:9])
