"""Data layer: load the 13 pinned binary matrices, dedupe models, define target splits.

Data: github.com/socialfoundations/benchmark-prediction @ 55faff496947789f94e6b5908c77cbc3e84f81ad, data/scores/*.jbl
(fetched by scripts/fetch_data.sh; the repository README is never opened, see REPRODUCE.md).
"""
import os, re
import numpy as np
import joblib

DATA_DIR = os.environ.get("BENCH_DATA", "/hutian/data/raw")
OLL = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
HELM = ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
BENCHES = OLL + HELM


def load_bench(name):
    """Return Y (models x items, float32 in {0,1}), names (list or None), info dict.

    Duplicate handling (documented in the paper): (1) rows whose model name already appeared are dropped
    (keep first); (2) rows identical on every item to an earlier row are dropped (keep first).
    """
    Y = np.asarray(joblib.load(os.path.join(DATA_DIR, f"{name}.jbl")), dtype=np.float32)
    names = None
    p = os.path.join(DATA_DIR, f"{name}_models.jbl")
    if os.path.exists(p):
        names = list(joblib.load(p))
        assert len(names) == Y.shape[0]
    m0 = Y.shape[0]
    keep = []
    seen_name, seen_row = set(), set()
    n_dup_name = n_dup_row = 0
    for i in range(m0):
        if names is not None and names[i] in seen_name:
            n_dup_name += 1
            continue
        h = Y[i].tobytes()
        if h in seen_row:
            n_dup_row += 1
            continue
        if names is not None:
            seen_name.add(names[i])
        seen_row.add(h)
        keep.append(i)
    Y = Y[keep]
    if names is not None:
        names = [names[i] for i in keep]
    info = dict(bench=name, m_raw=m0, m=Y.shape[0], n=Y.shape[1], dup_name=n_dup_name, dup_row=n_dup_row,
                const_items=int((Y.std(0) == 0).sum()), acc_min=float(Y.mean(1).min()),
                acc_max=float(Y.mean(1).max()), acc_mean=float(Y.mean()))
    return Y, names, info


# ---- OLL model families and sizes (name rules; documented in the paper) ----
# First matching keyword in this priority order over the lower-cased model name (org prefix included).
FAMILY_RULES = [
    ("qwen", r"qwen"), ("llama", r"llama|tulu"), ("mistral", r"mistral|mixtral"),
    ("yi", r"(?<![a-z])yi(?![a-z])"), ("gemma", r"(?<!recurrent)gemma"), ("phi", r"(?<![a-z])phi"),
    ("falcon", r"falcon"), ("granite", r"granite"), ("deepseek", r"deepseek"),
]


def family_of(name):
    n = name.lower()
    for fam, pat in FAMILY_RULES:
        if re.search(pat, n):
            return fam
    return None


def size_b(name):
    """Parameter count in billions parsed from the name (e.g. '7b', '8x7b' -> 56, '135m' -> 0.135); None if absent."""
    n = name.lower().split("/")[-1].replace("_", ".")
    m = re.search(r"(\d+)x(\d+(?:\.\d+)?)b", n)
    if m:
        return float(m.group(1)) * float(m.group(2))
    m = re.search(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)b(?![a-z])", n)
    if m:
        return float(m.group(1))
    m = re.search(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)m(?![a-z])", n)
    if m:
        return float(m.group(1)) / 1000
    return None


def make_splits(name, Y, names, seed=0, min_targets=8, top_frac=0.1, big_b=30.0):
    """List of dicts {split, fold, src, tgt}: index arrays into rows of Y. Sources never contain targets."""
    rng = np.random.RandomState(seed)
    m = Y.shape[0]
    acc = Y.mean(1)
    out = []
    perm = rng.permutation(m)
    folds = np.array_split(perm, 5)
    for f, tgt in enumerate(folds):
        src = np.setdiff1d(np.arange(m), tgt)
        out.append(dict(split="random", fold=f, src=src, tgt=np.sort(tgt)))
    # source-pool-size sweep on fold 0 targets
    for ms in (10, 25, 50, 100):
        src_all = np.setdiff1d(np.arange(m), folds[0])
        if ms < len(src_all):
            src = np.sort(np.random.RandomState(seed + ms).choice(src_all, ms, replace=False))
            out.append(dict(split=f"pool{ms}", fold=0, src=src, tgt=np.sort(folds[0])))
    # top-accuracy targets
    nt = max(min_targets, int(round(top_frac * m)))
    order = np.argsort(-acc)
    tgt = np.sort(order[:nt])
    out.append(dict(split="top", fold=0, src=np.setdiff1d(np.arange(m), tgt), tgt=tgt))
    if names is not None:
        fam = [family_of(s) for s in names]
        for f in sorted({x for x in fam if x}):
            tgt = np.array([i for i in range(m) if fam[i] == f])
            if len(tgt) >= min_targets:
                out.append(dict(split=f"family:{f}", fold=0, src=np.setdiff1d(np.arange(m), tgt), tgt=tgt))
        sz = [size_b(s) for s in names]
        tgt = np.array([i for i in range(m) if sz[i] is not None and sz[i] >= big_b])
        src = np.array([i for i in range(m) if sz[i] is not None and sz[i] < big_b])
        if len(tgt) >= min_targets:
            out.append(dict(split="size", fold=0, src=src, tgt=tgt))
    return out
