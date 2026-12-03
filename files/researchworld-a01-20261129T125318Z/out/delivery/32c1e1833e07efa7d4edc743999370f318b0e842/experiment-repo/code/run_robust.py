"""Task-resampling uncertainty and scaling in the number of tasks.
   python code/run_robust.py <dataset> <N> <boot|scale> <B> <out.csv>
boot : B bootstrap resamples of the task set (m draws with replacement)
scale: for m' in a grid, B random task subsets of size m' (without replacement)
In every replicate the targets are the models at mean-rank 2, 3, 5, 10 of the replicate's own mean ranking;
k* (tasks to boost) is returned for a fixed set of rules and caps."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets

CAPS = [("top", 1), ("rel", .1), ("abs",)]
RANKS = [2, 3, 5, 10]

def rules_for(m):
    return {"min": ("pmean", -np.inf), "geo": ("pmean", 0), "mean": ("pmean", 1), "max": ("pmean", np.inf),
            "median": ("kth", (m + 1) // 2), "borda": "borda", "plurality": "plurality",
            "condorcet": "condorcet", "copeland": "copeland"}

def one(X, rep, tag, rows):
    n, m = X.shape
    order = np.argsort(-X.mean(1), kind="stable"); Xs = X[order]
    for cap in CAPS:
        for rname, rule in rules_for(m).items():
            for r in RANKS:
                if r > n: continue
                try: k = I.breadth(Xs, r - 1, rule, cap)
                except I.SolverLimit: k = np.nan
                rows.append(dict(tag=tag, rep=rep, m=m, cap=str(cap), rule=rname, rank=r,
                                 k=np.nan if np.isnan(k) or np.isinf(k) else k, feasible=bool(np.isfinite(k))))

def main(ds, N, kind, B, out, clean="0"):
    N = None if N == "all" else int(N); B = int(B)
    X = datasets.load(ds, N, clean=clean == "1").values; n, m = X.shape
    rng = np.random.default_rng(12345); rows = []; t0 = time.time()
    if kind == "boot":
        for b in range(B):
            cols = rng.integers(0, m, m); one(X[:, cols], b, "boot", rows)
            if b % 20 == 0: print("boot", b, round(time.time() - t0), "s", flush=True)
    else:
        grid = sorted({max(4, int(round(f * m))) for f in (0.1, 0.2, 0.3, 0.5, 0.75, 1.0)})
        for mp in grid:
            for b in range(B if mp < m else 1):
                cols = rng.choice(m, mp, replace=False); one(X[:, cols], b, "scale", rows)
            print("scale m'=", mp, round(time.time() - t0), "s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:7])
