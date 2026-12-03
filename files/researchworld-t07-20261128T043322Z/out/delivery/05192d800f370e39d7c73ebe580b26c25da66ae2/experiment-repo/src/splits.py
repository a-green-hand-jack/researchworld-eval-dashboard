"""Regimes of model shift. Each split: dict(regime, split_id, tgt, src, meta). tgt/src index models of one benchmark."""
import numpy as np
from . import data
from .families import family_openllm, family_helm

FRONTIER_FRACS = (0.05, 0.10, 0.20)
IID_SPLITS, IID_FRAC = 5, 0.20


def families_for(bench, names):
    if names is None:
        return None
    f = family_openllm if bench in data.OPENLLM else family_helm
    return [f(n) for n in names]


def make_splits(bench, Y, names, seed=0, min_family=None, max_families=6):
    M = Y.shape[0]
    acc = Y.mean(1)
    fams = families_for(bench, names)
    out = []
    rng = np.random.default_rng(seed)
    for r in range(IID_SPLITS):
        perm = rng.permutation(M)
        k = int(round(IID_FRAC * M))
        out.append(dict(regime="iid", split_id=f"iid{r}", tgt=np.sort(perm[:k]), src=np.sort(perm[k:]), meta={}))
    order = np.argsort(-acc, kind="stable")
    for fr in FRONTIER_FRACS:
        k = max(2, int(round(fr * M)))
        tg = np.sort(order[:k])
        out.append(dict(regime="frontier", split_id=f"top{fr:.2f}", tgt=tg, src=np.setdiff1d(np.arange(M), tg), meta=dict(k=k, frac=fr)))
    if fams is not None:
        mf = min_family or (8 if bench in data.OPENLLM else 5)
        cnt = {}
        for f in fams:
            cnt[f] = cnt.get(f, 0) + 1
        big = [f for f, c in sorted(cnt.items(), key=lambda x: -x[1]) if c >= mf and not f.startswith("org:") or (c >= mf and f.startswith("org:"))][:max_families]
        fa = np.array(fams)
        for f in big:
            tg = np.where(fa == f)[0]
            out.append(dict(regime="family", split_id=f"fam:{f}", tgt=tg, src=np.where(fa != f)[0], meta=dict(family=f, size=len(tg))))
    return out, fams
