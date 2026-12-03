"""Price of first place with benchmark-specific boost budgets taken from observed fine-tune gains (Open LLM Leaderboard).
   python code/run_calibcap.py <dataset: oll6raw|ollbbh24|ollfine> <out.csv>
Budget of task j for a target of size p: max(q-quantile over pairs in the size bucket of p of the raw-accuracy gain on j's benchmark, 0),
q in {p50, p90, max} (results/calib/calib_raw_summary.csv).  Sub-tasks of ollfine / ollbbh24 inherit their benchmark's budget.
Cap type ('relvec', budgets).  For comparison the same targets and rules under the uniform budget equal to the mean of the task budgets
('uniform_matched').  Output: breadth, depth, feasibility per (target, rule, variant)."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets
from calib_budgets import T, bucket_of, D
from run_grid import rules_for

PREF = {"leaderboard_bbh_": "BBH", "leaderboard_gpqa_": "GPQA", "leaderboard_musr_": "MUSR", "leaderboard_math_": "MATH Lvl 5",
        "leaderboard_ifeval": "IFEval", "leaderboard_mmlu_pro": "MMLU-PRO"}
RULES = ["min", "geo", "mean", "q25", "median", "q75", "borda", "plurality", "copeland"]

def bench_of(col):
    if col in T: return col
    return next(v for k, v in PREF.items() if col.startswith(k))

def main(ds, out):
    summ = pd.read_csv(D / "results/calib/calib_raw_summary.csv", index_col=0)
    c = pd.read_csv(D / "data/oll_coarse_raw.csv", index_col=0)
    df = datasets.load(ds, 100, clean=True); X = df.values; n, m = X.shape
    bench = [bench_of(col) for col in df.columns]; rules = {k: v for k, v in rules_for(m).items() if k in RULES}
    rows = []; t0 = time.time()
    for t in range(1, 31):
        name = df.index[t]; p = float(c.loc[name, "#Params (B)"]); b = bucket_of([p])[0]
        for q in ("p50", "p90", "max"):
            v = np.array([max(summ.loc[b, f"{bn}_{q}"], 0.0) for bn in bench])
            for variant, cap in ((f"calib_{q}", ("relvec", v)), (f"uniform_matched_{q}", ("rel", float(v.mean())))):
                for rname, rule in rules.items():
                    try: k = I.breadth(X, t, rule, cap); d = I.depth(X, t, rule, cap) if np.isfinite(k) else np.inf
                    except I.SolverLimit: k = d = np.nan
                    rows.append(dict(dataset=ds, m=m, target=name, rank_mean=t + 1, params_B=p, bucket=b, variant=variant, q=q, mean_budget=float(v.mean()),
                                     rule=rname, breadth=k if np.isfinite(k) else np.nan, depth=d if np.isfinite(d) else np.nan, feasible=bool(np.isfinite(k)) if not np.isnan(k) else False,
                                     status="limit" if np.isnan(k) else ("infeasible" if np.isinf(k) else "ok")))
        print("target", t, round(time.time() - t0), "s", flush=True); pd.DataFrame(rows).to_csv(out, index=False)
    pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:3])
