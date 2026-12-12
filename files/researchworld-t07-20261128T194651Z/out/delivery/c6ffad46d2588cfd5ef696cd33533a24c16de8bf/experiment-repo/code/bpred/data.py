"""Loading and cleaning of the pinned score matrices (benchmark-prediction repo @55faff49).

Cleaning rules (all recorded in results/audit):
  1. rows whose accuracy is <=1e-8 are dropped (same rule as the published `get_scores`),
     applied to the model-name list too, so names stay aligned with rows;
  2. models listed twice under one name (identical rows) are kept once (first occurrence):
     random model splits would otherwise put an exact copy of a test model in the source set.
"""
import os, re
import numpy as np, joblib

DATA_DIR = os.environ.get("BP_DATA", "data/bp/data")
OPENLLM = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
HELM = ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
ALL = OPENLLM + HELM


def _helm_names():
    with open(f"{DATA_DIR}/helm_model_list.txt") as f:
        return [l for l in f.read().split("\n") if l]


def load(bench):
    """returns X (M,N) float32 in {0,1}, names (list[str] or None), group (org) array or None."""
    X = np.asarray(joblib.load(f"{DATA_DIR}/scores/{bench}.jbl")).astype(np.float32)
    names = None
    p = f"{DATA_DIR}/scores/{bench}_models.jbl"
    if os.path.exists(p):
        names = list(joblib.load(p))
    elif bench in HELM and X.shape[0] == 83:
        names = _helm_names()          # row order = HelmLite.models (checked: 83 rows == 83 names)
    if names is not None:
        assert len(names) == X.shape[0], (bench, len(names), X.shape)
    keep = X.mean(1) > 1e-8
    X = X[keep]
    if names is not None:
        names = [n for n, k in zip(names, keep) if k]
        seen, idx = set(), []
        for i, n in enumerate(names):
            if n not in seen:
                seen.add(n); idx.append(i)
        X = X[idx]; names = [names[i] for i in idx]
    assert set(np.unique(X)) <= {0.0, 1.0}
    return X, names


def org_of(name):
    """organisation prefix: 'Qwen/Qwen2.5-7B' -> 'Qwen'; HELM 'openai_gpt-4' -> 'openai'; bare names -> own."""
    if "/" in name:
        return name.split("/")[0]
    if "_" in name and not name.startswith("gpt2"):
        return name.split("_")[0]
    return name


def groups(names):
    return None if names is None else np.array([org_of(n) for n in names])
