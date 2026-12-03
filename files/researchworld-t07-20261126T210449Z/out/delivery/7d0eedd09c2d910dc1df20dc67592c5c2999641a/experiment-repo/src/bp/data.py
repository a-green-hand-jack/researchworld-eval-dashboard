"""Loading, de-duplication and hold-out regimes for the item-level 0/1 matrices.

Data: score matrices of github.com/socialfoundations/benchmark-prediction at commit
55faff496947789f94e6b5908c77cbc3e84f81ad (data/scores/*.jbl), downloaded by `scripts/get_data.sh`.
Only the data files are used (the objective bars that repository's code and paper).
"""
import os
import numpy as np
import joblib

DATA_DIR = os.environ.get("BP_DATA", "/hutian/data_raw")
OPENLLM = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
HELM = ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]


def family_of(name: str) -> str:
    """Organisation / user prefix; the cluster unit of the bootstrap and of family hold-out."""
    for sep in ("/", "_"):
        if sep in name:
            return name.split(sep)[0].lower()
    return name.lower()


def load(bench: str):
    """Return Y (models x items, float32 in {0,1}), model names, families.

    Rows with a repeated model name are byte-identical copies in the supplied files, so they are
    dropped (first occurrence kept); otherwise a test model would have an exact copy among sources.
    """
    Y = np.asarray(joblib.load(f"{DATA_DIR}/{bench}.jbl"), dtype=np.float32)
    if bench in HELM:
        names = open(f"{DATA_DIR}/helm_model_list.txt").read().split()
        if len(names) != Y.shape[0]:
            names = [f"helm_model_{i}" for i in range(Y.shape[0])]  # unnamed rows: no family info
    else:
        names = joblib.load(f"{DATA_DIR}/{bench}_models.jbl")
    seen, keep = set(), []
    for i, m in enumerate(names):
        if m not in seen:
            seen.add(m)
            keep.append(i)
    Y = Y[keep]
    names = [names[i] for i in keep]
    fam = np.array([family_of(m) for m in names])
    if bench in HELM:  # row-to-name alignment of the HELM lists is not documented: no family clustering
        fam = np.array([f"m{i}" for i in range(len(names))])
    return Y, names, fam


def folds(Y, fam, regime: str, seed: int = 0):
    """List of (fold_name, source_idx, test_idx).

    r0:      random model hold-out, 10 folds that partition the models
    r1_k:    top-k% of models by full accuracy held out (k in 5,10,20); sources = the rest
    r2_b:    rank-block hold-out, block b=0..9 (0 = weakest 10%, 9 = strongest 10% = r1_10);
             the same number of sources as r1_10, sources lie on both sides unless b is extreme
    thin_top / thin_rand: source-count controls (see code)
    r3:      family hold-out: whole organisations held out, 10 folds (greedy balanced)
    """
    M = Y.shape[0]
    acc = Y.mean(1)
    order = np.argsort(acc, kind="stable")
    out = []
    if regime == "r0":
        perm = np.random.default_rng(seed).permutation(M)
        for f, part in enumerate(np.array_split(perm, 10)):
            out.append((f"r0_{f}", np.setdiff1d(np.arange(M), part), np.sort(part)))
    elif regime.startswith("r1_"):
        k = int(regime[3:])
        nt = max(2, int(round(M * k / 100)))
        te = order[-nt:]
        out.append((regime, np.setdiff1d(np.arange(M), te), te))
    elif regime == "r2":
        for b, part in enumerate(np.array_split(order, 10)):
            out.append((f"r2_{b}", np.setdiff1d(np.arange(M), part), part))
    elif regime == "thin_top":  # control: top-10% test, sources = weakest 50% of models only
        nt = max(2, int(round(M * 0.10)))
        te = order[-nt:]
        out.append(("thin_top", order[: M // 2], te))
    elif regime == "thin_rand":  # control: r0 test sets, sources = random half of the remaining models
        perm = np.random.default_rng(seed).permutation(M)
        rng = np.random.default_rng(seed + 7)
        for f, part in enumerate(np.array_split(perm, 10)):
            rest = np.setdiff1d(np.arange(M), part)
            out.append((f"thin_rand_{f}", np.sort(rng.choice(rest, len(rest) // 2, replace=False)), np.sort(part)))
    elif regime == "r3":
        rng = np.random.default_rng(seed)
        fams = list(dict.fromkeys(fam[rng.permutation(M)]))
        sizes = {f: int((fam == f).sum()) for f in fams}
        bins = [[] for _ in range(10)]
        load_ = np.zeros(10)
        for f in sorted(fams, key=lambda f: -sizes[f]):
            j = int(np.argmin(load_))
            bins[j].append(f)
            load_[j] += sizes[f]
        for j, fs in enumerate(bins):
            te = np.where(np.isin(fam, fs))[0]
            out.append((f"r3_{j}", np.setdiff1d(np.arange(M), te), te))
    else:
        raise ValueError(regime)
    return out
