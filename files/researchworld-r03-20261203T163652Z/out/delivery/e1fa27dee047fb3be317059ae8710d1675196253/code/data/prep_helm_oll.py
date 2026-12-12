"""Build score matrices (models x benchmarks, NaN = missing) for HELM Lite v1.13.0 and the Open LLM Leaderboard.
usage: prep_helm_oll.py HELM_CORE_JSON OLL_PARQUET OUT_DIR
HELM: the 'Accuracy' table of groups/core_scenarios.json (10 scenarios; 'Mean win rate' column dropped), x100.
OLL : the six raw (0-1) benchmark accuracies x100, one row per leaderboard entry; Submission Date kept for temporal splits.
"""
import json, sys, os
import numpy as np, pandas as pd
helm, oll, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
t = json.load(open(helm))[0]
hdr = [h["value"] for h in t["header"]]
rows = {}
for r in t["rows"]:
    name = r[0]["value"]
    vals = [c.get("value") if isinstance(c.get("value"), (int, float)) else np.nan for c in r[2:]]
    rows[name] = [100 * v for v in vals]
H = pd.DataFrame.from_dict(rows, orient="index", columns=hdr[2:])
H.index.name = "model"
H.to_csv(os.path.join(out, "helm_lite.csv"))
d = pd.read_parquet(oll)
cols = ["IFEval Raw", "BBH Raw", "MATH Lvl 5 Raw", "GPQA Raw", "MUSR Raw", "MMLU-PRO Raw"]
O = d[["fullname", "Submission Date", "#Params (B)"] + cols].copy()
O[cols] = 100 * O[cols]
O = O.rename(columns={c: c.replace(" Raw", "") for c in cols})
O.to_csv(os.path.join(out, "oll.csv"), index=False)
print("helm", H.shape, "missing", int(H.isna().sum().sum()), "| oll", O.shape, "missing", int(O.isna().sum().sum()))
