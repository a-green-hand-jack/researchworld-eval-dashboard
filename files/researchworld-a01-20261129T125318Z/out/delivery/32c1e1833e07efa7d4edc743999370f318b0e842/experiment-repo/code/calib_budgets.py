"""Per-benchmark boost budgets from observed (parent, fine-tune) pairs, on the RAW accuracy scale of the six benchmarks.
   python code/calib_budgets.py   -> results/calib/calib_raw_summary.csv
Pairs are those of results/calib/calib_pairs.csv (non-merged, non-flagged children whose Base Model is a board row); the gain is recomputed
from data/oll_coarse_raw.csv (raw accuracy child - parent; bfloat16 row preferred).  Buckets by parent size as in calibration.py.
For each bucket and benchmark: quantiles p50, p90 and the maximum of the gain, and the bootstrap (resampling bases) 95% CI of p90."""
import pathlib, numpy as np, pandas as pd
D = pathlib.Path(__file__).resolve().parent.parent; T = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
BINS = [0, 1, 3, 8, 20, 50, 1e9]; LABS = ["<1B", "1-3B", "3-8B", "8-20B", "20-50B", ">=50B"]

def bucket_of(p): return pd.cut(pd.Series(p), BINS, labels=LABS, right=False).astype(str).values

def main():
    c = pd.read_csv(D / "data/oll_coarse_raw.csv", index_col=0)
    pref = c.sort_values("Precision", key=lambda s: (s != "bfloat16")).drop_duplicates("fullname").set_index("fullname")
    P = pd.read_csv(D / "results/calib/calib_pairs.csv")
    g = pd.DataFrame({t: pref.loc[P.child, t].values - pref.loc[P.parent, t].values for t in T}); g["parent"] = P.parent.values
    g["bucket"] = P.bucket.values; rng = np.random.default_rng(11); rows = []
    for b, x in g.groupby("bucket", observed=True):
        bases = x.parent.unique(); row = dict(bucket=b, pairs=len(x), bases=len(bases))
        for t in T:
            v = x[t].values; row[f"{t}_p50"], row[f"{t}_p90"], row[f"{t}_max"] = np.median(v), np.quantile(v, .9), v.max()
            grp = {k: z[t].values for k, z in x.groupby("parent")}; bs = []
            for _ in range(500):
                pick = rng.choice(len(bases), len(bases)); bs.append(np.quantile(np.concatenate([grp[bases[i]] for i in pick]), .9))
            row[f"{t}_p90_lo"], row[f"{t}_p90_hi"] = np.quantile(bs, [.025, .975])
        rows.append(row)
    out = pd.DataFrame(rows).set_index("bucket").loc[[l for l in LABS if l in set(g.bucket)]]
    out.to_csv(D / "results/calib/calib_raw_summary.csv"); print(out[[f"{t}_p90" for t in T] + ["pairs", "bases"]].round(3))

if __name__ == "__main__":
    main()
