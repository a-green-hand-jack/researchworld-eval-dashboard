"""Build the model x benchmark matrices ('suites') used in the study.
usage: build_suites.py MTEB_LONG_CSV MTEB_BENCHMARKS_JSON TASK_META_CSV PROC_DIR OUT_DIR
Each suite is written as OUT_DIR/<suite>.csv (rows: models, columns: benchmarks, empty = not reported).
A model enters a suite if it reports >= 90% of the suite's benchmarks (MTEB suites); the data-driven
`mteb_dense` suite is the block left after greedily dropping the sparsest model/task until density >= 0.95.
`<suite>_meta.csv` holds per-benchmark category (MTEB task type; HELM/OLL: the benchmark name).
"""
import json, sys, os
import numpy as np, pandas as pd
long_csv, bench_json, meta_csv, proc, out = sys.argv[1:6]
os.makedirs(out, exist_ok=True)
d = pd.read_csv(long_csv)
M = d.pivot_table(index="model", columns="task", values="score", aggfunc="mean")
B = json.load(open(bench_json))
tm = pd.read_csv(meta_csv).drop_duplicates("task").set_index("task")

def save(name, X, cat=None, extra=None):
    X.to_csv(os.path.join(out, f"{name}.csv"))
    cats = pd.Series({c: (cat.get(c, "other") if cat is not None else c) for c in X.columns}, name="category")
    cats.index.name = "task"
    cats.to_csv(os.path.join(out, f"{name}_meta.csv"))
    print(f"{name:12s} models={X.shape[0]:5d} benchmarks={X.shape[1]:4d} density={X.notna().values.mean():.3f} complete_models={int(X.notna().all(axis=1).sum())}", flush=True)

cat = tm["type"].to_dict()
suites = {"mteb_eng2": "MTEB(eng, v2)", "mteb_fra": "MTEB(fra, v1)", "mteb_deu": "MTEB(deu, v1)",
          "mteb_nld": "MTEB(nld, v1)", "mteb_rus": "MTEB(rus, v1.1)", "mteb_indic": "MTEB(Indic, v1)"}
for s, b in suites.items():
    cols = [t for t in B[b] if t in M.columns]
    sub = M[cols]
    sub = sub[sub.notna().mean(axis=1) >= 0.9].dropna(axis=1, how="all")
    save(s, sub, cat)

def prune(M, dens):
    M = M.copy()
    while M.notna().values.mean() < dens:
        r = M.notna().mean(axis=1); c = M.notna().mean(axis=0)
        if r.min() < c.min(): M = M.drop(index=r.idxmin())
        else: M = M.drop(columns=c.idxmin())
    return M
save("mteb_dense", prune(M, 0.95), cat)
H = pd.read_csv(os.path.join(proc, "helm_lite.csv"), index_col=0)
save("helm_lite", H)
O = pd.read_csv(os.path.join(proc, "oll.csv"))
O = O.set_index("fullname")
O.index.name = "model"
# keep the first entry for duplicate names (a model name can appear with several precisions)
O = O[~O.index.duplicated(keep="first")]
O[["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]].to_csv(os.path.join(out, "oll.csv"))
O[["Submission Date"]].to_csv(os.path.join(out, "oll_dates.csv"))
pd.Series({c: c for c in ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]}, name="category").rename_axis("task").to_csv(os.path.join(out, "oll_meta.csv"))
print("oll", O.shape)
