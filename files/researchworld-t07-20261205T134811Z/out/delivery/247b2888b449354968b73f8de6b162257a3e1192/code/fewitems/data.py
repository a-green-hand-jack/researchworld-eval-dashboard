"""Data loading, de-duplication, family rule and regimes (R random, X extrapolation, F family held-out)."""
import re
import numpy as np
import joblib

OPENLLM = ["ifeval", "musr", "gpqa", "arc_challenge", "bbh", "mmlu_pro", "openllm_math"]
HELM = ["gsm", "commonsense", "legalbench", "math", "med_qa", "mmlu"]
DEV = ["ifeval", "musr", "gpqa", "gsm"]
CONFIRM = ["arc_challenge", "bbh", "mmlu_pro", "openllm_math", "commonsense", "legalbench", "math", "med_qa", "mmlu"]


def load_bench(name, root="data/raw"):
    X = np.asarray(joblib.load(f"{root}/scores_{name}.jbl")).astype(np.uint8)
    names = list(joblib.load(f"{root}/models_{name}.jbl")) if name in OPENLLM else None
    # drop exact duplicate rows (same outcome on every item), keep the first
    _, first = np.unique(X, axis=0, return_index=True)
    keep = np.sort(first)
    nd = len(X) - len(keep)
    X = X[keep]
    if names is not None:
        names = [names[i] for i in keep]
    return X, names, nd


def _stem(name):
    org, sl, m = name.partition("/")
    if not sl:
        org, m = "", name
    s = re.split(r"[-_ ]", m.lower())[0]
    return org.lower(), re.sub(r"[\d.]+", "", s) or s


def families(names):
    """Name rule: (org, alphabetic stem of the model name). The token-union variant that also joined fine-tunes
    to their base models produced one giant family (about half the models) and was dropped; remaining
    near-duplicates are handled by pruning sources by row agreement (see make_splits)."""
    roots = {}
    return np.array([roots.setdefault(_stem(n), len(roots)) for n in names])


def agreement_to(X, tgt, src):
    """max over sources of fraction of items with identical outcome, per target."""
    A = X[tgt].astype(np.float32)
    B = X[src].astype(np.float32)
    ag = (A @ B.T + (1 - A) @ (1 - B).T) / X.shape[1]
    return ag.max(1)


class Split:
    def __init__(self, regime, sid, src, tgt):
        self.regime, self.sid, self.src, self.tgt = regime, sid, np.asarray(src), np.asarray(tgt)


def kappa_matrix(X):
    """chance-corrected agreement (Cohen kappa) between all pairs of model rows over all items"""
    A = X.astype(np.float32); N = X.shape[1]; p = A.mean(1)
    agree = (A @ A.T + (1 - A) @ (1 - A).T) / N
    pe = np.outer(p, p) + np.outer(1 - p, 1 - p)
    return (agree - pe) / np.maximum(1 - pe, 1e-9)


SIM_Q = 0.97     # tau_b = this quantile of kappa over all model pairs of the benchmark
SIM_CAP = 0.15   # largest similarity group, share of models


def sim_groups(K, cap=SIM_CAP):
    """average-linkage groups on 1-kappa, cut at the largest distance whose biggest group has at most cap*M models"""
    from scipy.cluster.hierarchy import linkage, fcluster
    from scipy.spatial.distance import squareform
    M = len(K); D = 1 - K; np.fill_diagonal(D, 0)
    Z = linkage(squareform(D, checks=False), "average")
    for t in np.linspace(Z[-1, 2], 0, 400):
        lab = fcluster(Z, t, "distance")
        if np.bincount(lab).max() <= max(2, int(cap * M)):
            return lab - 1
    return np.arange(M)


def make_splits(X, names, regimes=("R", "X", "F"), seed=0, nfold=5, top_frac=0.10):
    M = len(X)
    acc = X.mean(1)
    rng = np.random.default_rng(seed)
    out = []
    if "R" in regimes:
        perm = rng.permutation(M)
        for f in range(nfold):
            tgt = np.sort(perm[f::nfold]); src = np.setdiff1d(np.arange(M), tgt)
            out.append(Split("R", f, src, tgt))
    if "X" in regimes:
        k = max(8, int(round(top_frac * M)))
        order = np.argsort(-acc)
        tgt = np.sort(order[:k]); src = np.sort(order[k:])
        out.append(Split("X", 0, src, tgt))
    if "F" in regimes and names is not None:
        fam = families(names)
        ids = np.unique(fam)
        # greedy balanced assignment of families (largest first) to folds
        sizes = {i: (fam == i).sum() for i in ids}
        load = np.zeros(nfold); assign = {}
        for i in sorted(ids, key=lambda i: (-sizes[i], rng.random())):
            f = int(np.argmin(load)); assign[i] = f; load[f] += sizes[i]
        fold = np.array([assign[i] for i in fam])
        for f in range(nfold):
            tgt = np.where(fold == f)[0]; src = np.where(fold != f)[0]
            out.append(Split("F", f, src, tgt))
    if "S" in regimes:
        # similarity-held-out: whole similarity groups to folds, then sources with kappa > tau_b to any fold target are removed
        K = kappa_matrix(X)
        tau = float(np.quantile(K[np.triu_indices(len(K), 1)], SIM_Q))
        lab = sim_groups(K)
        sizes = np.bincount(lab)
        rs = np.random.default_rng(seed + 1)
        load = np.zeros(nfold); gf = {}
        for g in sorted(range(len(sizes)), key=lambda g: (-sizes[g], rs.random())):
            f = int(np.argmin(load)); gf[g] = f; load[f] += sizes[g]
        fold = np.array([gf[g] for g in lab])
        for f in range(nfold):
            tgt = np.where(fold == f)[0]; src = np.where(fold != f)[0]
            src = src[K[np.ix_(tgt, src)].max(0) <= tau]
            out.append(Split("S", f, src, tgt))
    return out
