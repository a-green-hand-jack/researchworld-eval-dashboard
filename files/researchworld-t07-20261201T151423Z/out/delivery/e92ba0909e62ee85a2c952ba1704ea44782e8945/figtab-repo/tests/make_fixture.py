"""Throw-away layout fixture: random numbers, NOT results. Written to a path outside the delivered tree
and used only to check geometry/type size of the plotting code."""
import sys, numpy as np, pandas as pd
rng = np.random.default_rng(0)
rows = []
bm = {"openllm_main": ["bbh", "mmlu_pro"], "helm": ["gsm", "mmlu"], "low_signal": ["gpqa"]}
for g, bs in bm.items():
    for b in bs:
        for m in ["SRS", "Stratified", "SRS+calib", "kNN", "Best-k", "Anchor Points", "tinyBenchmarks", "metabench", "Assessor", "SADE"]:
            v = float(np.exp(rng.normal(0, .4)))
            rows.append(dict(level="group", benchmark=g, group=g, split="family_interp", S="all", k=50, method=m, metric="ESS_ratio",
                             value=v, ci_lo=v * .7, ci_hi=v * 1.4, n_targets=40, n_families=30, flag="ok"))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False)
