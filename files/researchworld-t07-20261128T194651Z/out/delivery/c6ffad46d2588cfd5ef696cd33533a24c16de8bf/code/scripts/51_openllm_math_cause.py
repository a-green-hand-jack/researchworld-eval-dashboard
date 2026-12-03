"""Why the cross-fitted AIPW Wald interval under-covers on openllm_math (family, random): coverage by size of the true accuracy and by zero-width intervals.
  python -I code/scripts/51_openllm_math_cause.py DRAWS_DIR OUT.csv
Rows: benchmark in {openllm_math, other Open LLM benchmarks}, protocol, n, group (truth <= 0.02 or > 0.02); columns: share of (model, draw) rows,
Wald coverage, share of intervals of zero width (all sampled items answered 0 or 1), coverage of the rows with positive width."""
import sys, glob, os
import numpy as np, pandas as pd
src, out = sys.argv[1:3]
rows = []
for b in ["openllm_math", "arc_challenge", "bbh", "gpqa", "ifeval", "math", "mmlu_pro", "musr"]:
    for f in glob.glob(os.path.join(src, f"benchmark={b}", "part-default-auto-main-*.parquet")):
        d = pd.read_parquet(f, columns=["protocol", "method", "interval", "n", "model", "estimate", "truth", "lo90", "hi90", "split_id", "draw"])
        d = d[(d.method == "aipw_crossfit") & (d.interval == "wald") & d.n.isin([50, 100]) & d.protocol.isin(["topk", "family", "random"])]
        if not len(d): continue
        d["cov"] = (d.lo90 <= d.truth) & (d.truth <= d.hi90)
        d["zero"] = (d.hi90 - d.lo90) <= 1e-12
        d["grp"] = np.where(d.truth <= 0.02, "truth<=0.02", "truth>0.02")
        d["bench"] = "openllm_math" if b == "openllm_math" else "other_openllm"
        rows.append(d[["bench", "protocol", "n", "grp", "cov", "zero"]])
D = pd.concat(rows)
g = D.groupby(["bench", "protocol", "n", "grp"], observed=True)
R = g.agg(rows=("cov", "size"), coverage=("cov", "mean"), zero_width_share=("zero", "mean")).reset_index()
R["share_of_rows"] = R.rows / R.groupby(["bench", "protocol", "n"]).rows.transform("sum")
pos = D[~D.zero].groupby(["bench", "protocol", "n", "grp"], observed=True)["cov"].mean().rename("coverage_positive_width").reset_index()
R = R.merge(pos, on=["bench", "protocol", "n", "grp"], how="left")
R.to_csv(out, index=False)
print(R.round(3).to_string())
