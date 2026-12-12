"""Loaders: return dict with S (models x tasks score matrix), N (item counts per task), model names, task names, meta."""
import json, os
import numpy as np, pandas as pd
CACHE = os.environ.get("DATA_DIR", "/hutian/cache")
HELM_DIR = f"{CACHE}/helm/mmlu/benchmark_output/releases/v1.13.0/groups"

def load_helm():
    acc = json.load(open(f"{HELM_DIR}/mmlu_subjects.json"))
    A = [t for t in acc if t["title"] == "Accuracy"][0]
    G = [t for t in acc if t["title"] == "General information"][0]
    cols = [h["value"] for h in A["header"]]
    models = [r[0]["value"] for r in A["rows"]]
    gcols = [h["value"] for h in G["header"]]
    assert models == [r[0]["value"] for r in G["rows"]]
    tasks = [c[:-5] for c in cols[2:]]  # drop " - EM"
    S = np.array([[c.get("value", np.nan) if c.get("value") is not None else np.nan for c in r[2:]] for r in A["rows"]], float)
    overall = np.array([r[1].get("value") if r[1].get("value") is not None else np.nan for r in A["rows"]], float)
    N = np.array([[r[gcols.index(f"{t} - # eval")].get("value", np.nan) or np.nan for t in tasks] for r in G["rows"]], float)
    return dict(S=S, N=N, models=models, tasks=tasks, official=overall)

def load_oll():
    df = pd.read_parquet(f"{CACHE}/oll/contents.parquet")
    return df
