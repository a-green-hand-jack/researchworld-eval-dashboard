"""Describe the matrices used: results/datasets.csv (one row per dataset), results/benchmarks.csv, results/models.csv.
usage: python dataset_info.py OUTDIR"""
import warnings, sys, os
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from hbp.data import LOADERS
from make_results_names import NAMES, PIN
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
D, Bm, Mo = [], [], []
for k in ["mteb_eng_v2", "mteb_eng_v1", "mteb_multi", "mteb_sparse", "olb", "helm_lite"]:
    ds = LOADERS[k](); X = ds["X"]; M, N = X.shape
    D.append((k, NAMES[k], M, N, 100 * float((~np.isnan(X)).mean()), len(set(ds["groups"])), "yes" if ds.get("dates") is not None else "no", PIN[k]))
    for j, t in enumerate(ds["tasks"]):
        Bm.append((k, t, ds["types"][j] if ds.get("types") else "", int((~np.isnan(X[:, j])).sum()), float(np.nanmean(X[:, j])), float(np.nanstd(X[:, j]))))
    for i, m in enumerate(ds["models"]):
        Mo.append((k, m, ds["groups"][i], int((~np.isnan(X[i])).sum())))
pd.DataFrame(D, columns=["dataset", "name", "n_models", "n_benchmarks", "pct_observed", "n_families", "has_dates", "source_and_pin"]).to_csv(f"{out}/datasets.csv", index=False)
pd.DataFrame(Bm, columns=["dataset", "benchmark", "task_type", "n_models_observed", "mean_score_points", "sd_score_points"]).to_csv(f"{out}/benchmarks.csv", index=False)
pd.DataFrame(Mo, columns=["dataset", "model", "family", "n_benchmarks_observed"]).to_csv(f"{out}/models.csv", index=False)
