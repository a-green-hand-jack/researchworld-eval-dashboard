"""Load datasets, split, train LR/GBT/MLP, choose background and instances. Writes artifacts to $EXP_ART/<dataset>.pkl"""
import sys, os, pickle, json, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
from common import *

SPLIT_SEED = 0
N_POOL, N_BOUND = 100, 30
MAX_TRAIN = 30000
def load_sweep(name):
    """'<dataset>_d<k>_o<order>': first k attributes of the dataset in a fixed random order (nested subsets; order seed 1000+order)."""
    m = re.fullmatch(r"(\w+?)_d(\d+)_o(\d)", name)
    if not m: return load_dataset(name)
    base, k, o = m.group(1), int(m.group(2)), int(m.group(3))
    X, y, cat = load_dataset(base)
    perm = np.random.default_rng(1000 + o).permutation(X.shape[1])
    keep = [X.columns[i] for i in perm[:k]]
    return X[keep], y, [c for c in cat if c in keep]
def main(name):
    X, y, cat = load_sweep(name)
    cols = list(X.columns); cat_idx = [cols.index(c) for c in cat]
    Xa = X.values
    Xtr, Xte, ytr, yte = train_test_split(Xa, y, test_size=0.3 if len(Xa) < 5000 else 5000, random_state=SPLIT_SEED, stratify=y)
    if len(Xtr) > MAX_TRAIN:
        sel = np.random.default_rng(SPLIT_SEED).choice(len(Xtr), MAX_TRAIN, replace=False); Xtr, ytr = Xtr[sel], ytr[sel]
    rng = np.random.default_rng(SPLIT_SEED + 1)
    B = Xtr[rng.choice(len(Xtr), M_BG, replace=False)]
    out = dict(name=name, cols=cols, cat_idx=cat_idx, Xtr=Xtr, ytr=ytr, Xte=Xte, yte=yte, B=B, models={}, info={})
    out["info"] = dict(n_rows=len(Xa), d=Xa.shape[1], n_train=len(Xtr), n_test=len(Xte), pos_rate=float(y.mean()))
    pool = rng.choice(len(Xte), min(N_POOL, len(Xte)), replace=False)
    rest = np.setdiff1d(np.arange(len(Xte)), pool)
    for kind in ["lr", "gbt", "mlp"]:
        mdl = Model(kind, Xtr, ytr, cat_idx, seed=SPLIT_SEED)
        p = mdl.pipe.predict_proba(Xte)[:, 1]
        auc = roc_auc_score(yte, p)
        bnd = rest[np.argsort(np.abs(p[rest] - 0.5))[:N_BOUND]]
        out["models"][kind] = dict(model=mdl, auc=float(auc), pool=pool, boundary=bnd)
        out["info"][f"auc_{kind}"] = float(auc)
        print(name, kind, "test AUC %.4f" % auc, flush=True)
    os.makedirs(ART, exist_ok=True)
    pickle.dump(out, open(f"{ART}/{name}.pkl", "wb"))
    json.dump(out["info"], open(f"{ART}/{name}.info.json", "w"))
    print(out["info"])
if __name__ == "__main__":
    main(sys.argv[1])
