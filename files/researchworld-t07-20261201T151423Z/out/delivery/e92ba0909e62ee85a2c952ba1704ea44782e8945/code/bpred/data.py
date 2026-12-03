"""Data loading, family grouping, duplicate merging and source/target splits.

Data: Zhang-Dorner-Hardt benchmark-prediction repo, commit 55faff49..., data/scores/*.jbl
(see REPRODUCE.md).  Matrices are cast explicitly to 0/1 uint8.
"""
import os, re
import numpy as np
import joblib

SCORES = os.environ.get("BP_SCORES", "/hutian/data/bp/data/scores")
LISTS = os.path.join(os.path.dirname(SCORES))

OPENLLM = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
HELM = ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
ALL = OPENLLM + HELM
GROUP = {**{b: "openllm_main" for b in ["arc_challenge", "bbh", "ifeval", "mmlu_pro"]},
         **{b: "helm" for b in HELM},
         **{b: "low_signal" for b in ["gpqa", "musr", "openllm_math"]}}


def family_of(name):
    """org + first name token (digits stripped): '01-ai/Yi-1.5-34B-Chat' -> '01-ai/yi'."""
    if "/" in name:
        org, nm = name.split("/", 1)
    elif "_" in name:
        org, nm = name.split("_", 1)
    else:
        org, nm = "", name
    tok = re.split(r"[-_. ]", nm.lower())[0]
    tok2 = re.sub(r"\d+$", "", tok)
    return org.lower() + "/" + (tok2 if tok2 else tok)


def load(bench):
    """Return dict: X (M x N uint8, unique rows), names, fam (global family label), raw_rows, n_dup."""
    X = np.asarray(joblib.load(os.path.join(SCORES, bench + ".jbl")))
    X = (X > 0.5).astype(np.uint8)
    names = None
    mp = os.path.join(SCORES, bench + "_models.jbl")
    if os.path.exists(mp):
        names = list(joblib.load(mp))
    elif bench in HELM:
        hl = open(os.path.join(LISTS, "helm_model_list.txt")).read().split()
        if len(hl) == X.shape[0]:
            names = hl
    raw = X.shape[0]
    if names is None:
        fam = np.array(["unnamed/%d" % i for i in range(raw)])
    else:
        assert len(names) == raw, (bench, len(names), raw)
        fam = np.array([family_of(n) for n in names])
    # merge exact duplicate rows (keep first occurrence)
    _, first = np.unique(X, axis=0, return_index=True)
    keep = np.sort(first)
    X = X[keep]
    fam = fam[keep]
    nm = np.array(names)[keep] if names is not None else np.array(["?"] * len(keep))
    return dict(X=X, fam=fam, names=nm, raw_rows=raw, n_dup=raw - len(keep), has_names=names is not None)


def split_interp(fam, acc, rng, frac=0.25, blocked=True):
    """Family-blocked (default) interpolation split: random families become targets until >= frac of
    models are targets.  blocked=False: random models."""
    M = len(fam)
    nt = int(round(frac * M))
    if not blocked:
        perm = rng.permutation(M)
        return np.sort(perm[nt:]), np.sort(perm[:nt])
    fams = np.unique(fam)
    order = rng.permutation(len(fams))
    tgt = np.zeros(M, bool)
    for j in order:
        tgt |= fam == fams[j]
        if tgt.sum() >= nt:
            break
    return np.where(~tgt)[0], np.where(tgt)[0]


def split_extrap(fam, acc, rng, top=0.20, pool=0.85):
    """Extrapolation split: draw a random 85% of families as the pool; within the pool the top-20% models by
    accuracy are targets; sources = pool models of strictly lower accuracy than every target and not in any
    target family."""
    fams = np.unique(fam)
    keepf = set(rng.choice(fams, size=int(np.ceil(pool * len(fams))), replace=False))
    inpool = np.array([f in keepf for f in fam])
    idx = np.where(inpool)[0]
    nt = int(round(top * len(idx)))
    order = idx[np.argsort(-acc[idx], kind="stable")]
    tgt = order[:nt]
    thr = acc[tgt].min()
    tf = set(fam[tgt])
    src = np.array([i for i in idx if acc[i] < thr and fam[i] not in tf])
    return np.sort(src), np.sort(tgt)


def subsample_sources(src, fam, S, rng):
    """S source models drawn by random family order (keeps the family structure): take whole families in random
    order, truncating the last, until S models."""
    if S is None or S >= len(src):
        return src
    fs = np.unique(fam[src])
    out = []
    for j in rng.permutation(len(fs)):
        out.extend(src[fam[src] == fs[j]].tolist())
        if len(out) >= S:
            break
    out = np.array(out)
    if len(out) > S:
        out = rng.choice(out, size=S, replace=False)
    return np.sort(out)
