"""Does the benchmark score implied by the sub-task board (unweighted mean of the benchmark's sub-tasks; IFEval = mean of its two scores) equal the board's own
benchmark score (`<bench> Raw` of the OLB contents)?  Decides whether bundled plans (a benchmark lifted as a block) reproduce the board's benchmark-level rule.
Usage: check_bench_scores.py OUT.csv"""
import sys, numpy as np, pandas as pd
import boards
B = boards.olb_sub(); m = B["meta"]; bench = B["bench"]
raw = {"ifeval": "IFEval Raw", "bbh": "BBH Raw", "math": "MATH Lvl 5 Raw", "gpqa": "GPQA Raw", "musr": "MUSR Raw", "mmlu_pro": "MMLU-PRO Raw"}
rows = []
for j, n in enumerate(B["bench_names"]):
    d = bench[:, j] - m[raw[n]].values.astype(float); ok = np.isfinite(d)
    rows.append(dict(benchmark=n, n_models=int(ok.sum()), n_subtasks=int((B["groups"] == n).sum()), mean_diff=float(d[ok].mean()), max_abs_diff=float(np.abs(d[ok]).max()),
                     share_within_1e3=float((np.abs(d[ok]) < 1e-3).mean()), share_within_1pt=float((np.abs(d[ok]) < 0.01).mean()),
                     corr=float(np.corrcoef(bench[ok, j], m[raw[n]].values.astype(float)[ok])[0, 1])))
cols = B["tasks"]
for r in rows:      # item-count (n:) weighted pooling, where the n: columns exist (IFEval has none)
    idx = [i for i, x in enumerate(cols) if x.split("/")[0] == r["benchmark"]]; ncol = ["n:" + cols[i] for i in idx]
    if all(c in m.columns for c in ncol):
        N = m[ncol].values.astype(float); w = (B["S"][:, idx] * N).sum(1) / N.sum(1); d = w - m[raw[r["benchmark"]]].values.astype(float)
        r["share_within_1e3_nweighted"] = float((np.abs(d) < 1e-3).mean()); r["max_abs_diff_nweighted"] = float(np.nanmax(np.abs(d)))
R = pd.DataFrame(rows); R.to_csv(sys.argv[1], index=False); print(R.round(4).to_string())
