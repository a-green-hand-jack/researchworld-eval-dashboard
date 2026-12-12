"""Step 1: fit the four models for a dataset (model seed 0), fix the background and the instance sets.
usage: prep.py DATASET   -> $WORK/prep/DATASET.pkl
"""
import os, sys, pickle, time, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from shapstab import data, models

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
K = 50
N_POP, N_STRAT_PER_BIN, N_BINS = 100, 25, 4


def main(name):
    ds = data.load(name)
    d = ds["X"].shape[1]
    B = ds["Xtr"][np.random.default_rng(2000).choice(len(ds["Xtr"]), K, replace=False)]
    nte = len(ds["Xte"])
    pop = np.random.default_rng(3000).choice(nte, N_POP, replace=False)
    rest = np.setdiff1d(np.arange(nte), pop)
    if len(rest) > 5000:
        rest = np.random.default_rng(3500).choice(rest, 5000, replace=False)
    out = dict(name=name, d=d, B=B, names=ds["names"], pop=pop, ds_meta=dict(cat=ds["cat"], levels=ds["levels"]),
               n_train=len(ds["Xtr"]), n_test=nte, pos_rate=float(ds["y"].mean()), models={}, inst={})
    for kind in models.MODEL_KINDS:
        t = time.time()
        m = models.fit_model(kind, ds, seed=0)
        p_rest = m.predict(ds["Xte"][rest]); marg = np.abs(p_rest - 0.5)
        edges = np.quantile(marg, np.linspace(0, 1, N_BINS + 1))
        b = np.clip(np.searchsorted(edges, marg, side="right") - 1, 0, N_BINS - 1)
        rng = np.random.default_rng(4000)
        strat, grp = [], []
        for q in range(N_BINS):
            c = np.where(b == q)[0]
            sel = rng.choice(c, min(N_STRAT_PER_BIN, len(c)), replace=False)
            strat += list(rest[sel]); grp += [q + 1] * len(sel)
        rows = np.concatenate([pop, np.array(strat, int)]); group = np.concatenate([np.zeros(len(pop), int), grp])
        px = m.predict(ds["Xte"][rows])
        out["inst"][kind] = dict(rows=rows, group=group, X=ds["Xte"][rows], p=px, margin=np.abs(px - 0.5),
                                 y=ds["yte"][rows])
        out["models"][kind] = m
        print(name, kind, "auc %.4f acc %.4f fit %.1fs" % (m.test_auc, m.test_acc, time.time() - t), flush=True)
    os.makedirs(f"{WORK}/prep", exist_ok=True)
    pickle.dump(out, open(f"{WORK}/prep/{name}.pkl", "wb"))
    json.dump({k: dict(auc=m.test_auc, acc=m.test_acc) for k, m in out["models"].items()} | dict(
        n_train=out["n_train"], n_test=nte, d=d, pos_rate=out["pos_rate"]),
        open(f"{WORK}/prep/{name}_models.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
