"""H2: model-level non-additivity 1-R^2 of a backfitted additive fit (20 quantile bins per numeric feature, one level per category)
to the model's P(y=1) on 2000 test rows. usage: nonadditivity.py DATASET -> $WORK/nonadd/DATASET.json"""
import os, sys, json, pickle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from shapstab import data

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")


def codes(x, is_cat, nb=20):
    if is_cat or len(np.unique(x)) <= nb:
        return np.unique(x, return_inverse=True)[1]
    edges = np.unique(np.quantile(x, np.linspace(0, 1, nb + 1)[1:-1]))
    return np.searchsorted(edges, x, side="right")


def additive_r2(X, y, cat, iters=50):
    C = [codes(X[:, j], bool(cat[j])) for j in range(X.shape[1])]
    mu = y.mean(); f = [np.zeros(c.max() + 1) for c in C]
    for _ in range(iters):
        for j, c in enumerate(C):
            r = y - mu - sum(f[k][C[k]] for k in range(len(C)) if k != j)
            f[j] = np.bincount(c, r, minlength=len(f[j])) / np.maximum(np.bincount(c, minlength=len(f[j])), 1)
    fit = mu + sum(f[k][C[k]] for k in range(len(C)))
    return float(1 - ((y - fit) ** 2).sum() / ((y - mu) ** 2).sum())


def main(name):
    ds = data.load(name); prep = pickle.load(open(f"{WORK}/prep/{name}.pkl", "rb"))
    cat = np.asarray(prep["ds_meta"]["cat"], bool)
    rows = np.random.default_rng(5000).choice(len(ds["Xte"]), min(2000, len(ds["Xte"])), replace=False)
    X = ds["Xte"][rows]
    out = {}
    for kind, m in prep["models"].items():
        out[kind] = 1 - additive_r2(X, m.predict(X), cat)
    os.makedirs(f"{WORK}/nonadd", exist_ok=True)
    json.dump(out, open(f"{WORK}/nonadd/{name}.json", "w"), indent=1)
    print(name, {k: round(v, 4) for k, v in out.items()})


if __name__ == "__main__":
    main(sys.argv[1])
