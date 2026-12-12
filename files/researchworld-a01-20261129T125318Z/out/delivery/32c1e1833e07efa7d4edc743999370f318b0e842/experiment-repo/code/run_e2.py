"""E2: price against the number of tasks m, on the same models.
   python code/run_e2.py <helm57|ollfine> <N> <reps> <out.csv> [clean 0|1]
helm57 : random task subsets of size m' (without replacement), `reps` per size, all rules paired on the same subset.
ollfine: random sub-task subsets (same design) and, for the same models, the *bundled* board: the six benchmark-level
         scores = mean of the benchmark's sub-tasks (BBH 24, GPQA 3, MUSR 3, MATH 7, IFEval 1, MMLU-Pro 1),
         with targets chosen on the 39-sub-task mean ranking, so bundled and free plans are about the same models.
Budget B is in sigma units of the task it is applied to: sigma_j is the std of task j over the full board.
Per (rep, size, target, rule, B): breadth k* (tasks), k*/m, feasibility.  Targets: models at mean-rank 2,3,5,8 of the subset."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets

SIG = [0.5, 1.0, 2.0]
RANKS = [2, 3, 5, 8]
BUNDLE = {"BBH": "leaderboard_bbh_", "GPQA": "leaderboard_gpqa_", "MUSR": "leaderboard_musr_", "MATH": "leaderboard_math_",
          "IFEval": "leaderboard_ifeval", "MMLU-PRO": "leaderboard_mmlu_pro"}

def rules_for(m):
    return {"min": ("pmean", -np.inf), "geo": ("pmean", 0), "mean": ("pmean", 1),
            "q25": ("kth", int(np.ceil(0.75 * m))), "median": ("kth", (m + 1) // 2), "q75": ("kth", int(np.ceil(0.25 * m))),
            "borda": "borda", "plurality": "plurality", "copeland": "copeland"}

def solve(X, sigfull, order_t, size_tag, rep, rows, kind):
    n, m = X.shape
    for tr in RANKS:
        t = order_t[tr - 1]
        for rname, rule in rules_for(m).items():
            for s in SIG:
                try: k = I.breadth(X, t, rule, ("relvec", s * sigfull))
                except I.SolverLimit: k = np.nan
                rows.append(dict(kind=kind, size=size_tag, m=m, rep=rep, rank=tr, rule=rname, sig=s,
                                 k=np.nan if np.isnan(k) or np.isinf(k) else k, feasible=bool(np.isfinite(k)) if not np.isnan(k) else False,
                                 frac=np.nan if np.isnan(k) or np.isinf(k) else k / m))

def main(ds, N, reps, out, clean="0"):
    N = int(N); reps = int(reps); clean = clean == "1"
    full = datasets.load(ds, None, clean=clean)
    full_N = full.iloc[:N]
    A = full_N.values; sigall = full.values.std(0, ddof=1); sigall = np.maximum(sigall, 1e-6)
    n, M = A.shape
    sizes = [6, 12, 24, 40, 57] if ds == "helm57" else [6, 12, 24, M]
    sizes = [s for s in sizes if s <= M]
    rng = np.random.default_rng(2024); rows = []; t0 = time.time()
    for mp in sizes:
        for r in range(reps if mp < M else 1):
            cols = np.sort(rng.choice(M, mp, replace=False)) if mp < M else np.arange(M)
            Xs = A[:, cols]; order = np.argsort(-Xs.mean(1), kind="stable")
            solve(Xs[order], sigall[cols], np.arange(n), "free", r, rows, "random")
        print("size", mp, round(time.time() - t0), "s", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)
    if ds == "ollfine":
        names = list(full.columns)
        B = np.column_stack([A[:, [i for i, c in enumerate(names) if c.startswith(p)]].mean(1) for p in BUNDLE.values()])
        Bfull = np.column_stack([full.values[:, [i for i, c in enumerate(names) if c.startswith(p)]].mean(1) for p in BUNDLE.values()])
        sigB = np.maximum(Bfull.std(0, ddof=1), 1e-6)
        order = np.argsort(-A.mean(1), kind="stable")           # targets by the 39-sub-task mean ranking
        solve(B[order], sigB, np.arange(n), "bundled", 0, rows, "bundled")
        # free plans on the same models and the same targets (all 39 sub-tasks), for the paired comparison
        solve(A[order], sigall, np.arange(n), "free_all", 0, rows, "free_all")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("done", round(time.time() - t0), "s", flush=True)

if __name__ == "__main__":
    main(*sys.argv[1:6])
