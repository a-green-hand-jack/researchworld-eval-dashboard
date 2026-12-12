"""Loading of the 13 binary item-by-model score matrices (pinned benchpred commit 55faff49)."""
import os
import re
import joblib
import numpy as np

DATA_DIR = os.environ.get("BP_DATA", "/hutian/data/bp/data")
OPENLLM = ["ifeval", "openllm_math", "mmlu_pro", "arc_challenge", "bbh", "gpqa", "musr"]
HELM = ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
BENCHMARKS = OPENLLM + HELM
# related benchmarks are one unit in benchmark-level tests (Brief)
UNITS = {"mmlu": "mmlu", "mmlu_pro": "mmlu", "math": "math", "openllm_math": "math"}


def _helm_models():
    return [l.strip() for l in open(os.path.join(DATA_DIR, "helm_model_list.txt")) if l.strip()]


def family(name):
    """Base-model family of a model name (heuristic documented in README): org/model -> org plus the
    leading alphabetic stem of the model name, e.g. 'meta-llama/Meta-Llama-3-8B-Instruct' -> 'meta-llama/meta-llama';
    fine-tunes sharing org+stem share a family. HELM names 'org_model' -> same rule."""
    name = name.replace("__", "/")
    if "/" in name:
        org, m = name.split("/", 1)
    elif "_" in name:
        org, m = name.split("_", 1)
    else:
        org, m = "", name
    m = m.lower()
    stem = re.split(r"[-_.\d]", m)[0] if re.split(r"[-_.\d]", m)[0] else m
    if stem in ("meta", "qwen", "llama", "mistral", "gemma", "phi", "yi"):
        stem = stem
    return f"{org.lower()}/{stem}"


def load(name, dedup=False):
    """Return Y (models x items, uint8), model names; rows with zero accuracy removed as in benchpred.get_scores.
    dedup=True (sensitivity analysis only) keeps the first of each group of identical item columns."""
    Y = joblib.load(os.path.join(DATA_DIR, "scores", f"{name}.jbl"))
    if name in OPENLLM:
        models = list(joblib.load(os.path.join(DATA_DIR, "scores", f"{name}_models.jbl")))
    else:
        models = _helm_models()
    Y = np.asarray(Y)
    assert len(np.unique(Y)) == 2, name
    keep = Y.mean(1) > 1e-8
    Y = Y[keep].astype(np.uint8)
    models = [m for m, k in zip(models, keep) if k]
    if len(models) != Y.shape[0]:
        models = [f"model{i}" for i in range(Y.shape[0])]
    if dedup:
        _, first = np.unique(Y.T, axis=0, return_index=True)
        Y = Y[:, np.sort(first)]
    return Y, models


def split(Y, kind, seed=0):
    """Extrapolation (bottom 50% sources, top 30% targets by true accuracy) or interpolation (random 75/25),
    as in the starter paper's main.py.  Exploratory variants: 'extrap_c<pct>' = bottom pct% of models are sources
    (gap by construction, Fig 1), same top-30% targets; 'extrap_c<pct>_k<pct2>' additionally keeps a random subset
    of pct2% of the models as sources (equal-source-count sensitivity; subset drawn with `seed`)."""
    M = Y.shape[0]
    if kind == "extrapolation":
        order = np.argsort(Y.mean(1), kind="stable")
        return order[: int(0.5 * M)], order[-int(0.3 * M):]
    if kind.startswith("extrap_c"):
        order = np.argsort(Y.mean(1), kind="stable")
        parts = kind[len("extrap_c"):].split("_k")
        nT = int(0.3 * M)
        S = order[: min(int(int(parts[0]) / 100 * M), M - nT)]
        if len(parts) > 1:
            k = int(int(parts[1]) / 100 * M)
            S = np.sort(np.random.RandomState(seed).permutation(S)[:k]) if k < len(S) else S
        return S, order[-nT:]
    rng = np.random.RandomState(seed)
    perm = rng.permutation(M)
    nt = int(0.25 * M)
    return np.sort(perm[nt:]), np.sort(perm[:nt])
