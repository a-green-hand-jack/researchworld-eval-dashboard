"""Build train/test split, background pool, explained instances, and train all models.
Usage: python code/prep.py [dataset ...]   (writes results/artifacts/<dataset>/...)"""
import sys, os, json, time
import numpy as np, joblib
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, accuracy_score
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

N_INST = 50
MODEL_SEEDS = {"lr": [0], "rf": [0, 1, 2, 3, 4], "xgb": [0, 1, 2, 3, 4], "mlp": [0, 1, 2, 3, 4]}

def main(names):
    for ds in names:
        t0 = time.time()
        X, y, fn, cat = load_dataset(ds)
        Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=0, stratify=y)
        if len(Xtr) > 28000:  # cap sizes for the big datasets (fixed seed)
            Xtr, ytr = Xtr[:28000], ytr[:28000]
        if len(Xte) > 6000:
            Xte, yte = Xte[:6000], yte[:6000]
        med = np.nanmedian(Xtr, axis=0)
        med = np.where(np.isnan(med), 0.0, med)
        Xtr = np.where(np.isnan(Xtr), med, Xtr); Xte = np.where(np.isnan(Xte), med, Xte)
        rng = np.random.RandomState(1)
        bgpool = Xtr[rng.permutation(len(Xtr))[:500]]
        inst_idx = np.sort(rng.permutation(len(Xte))[:N_INST])
        d = os.path.join(RES, "artifacts", ds); os.makedirs(d, exist_ok=True)
        np.savez(os.path.join(d, "data.npz"), Xtr=Xtr, ytr=ytr, Xte=Xte, yte=yte, bgpool=bgpool,
                 inst_idx=inst_idx, names=np.array(fn), cat=np.array(cat, dtype=int))
        info = {"dataset": ds, "n_train": len(Xtr), "n_test": len(Xte), "d": Xtr.shape[1], "n_cat": len(cat),
                "pos_rate_train": float(ytr.mean()), "models": {}}
        for kind, seeds in MODEL_SEEDS.items():
            for s in seeds:
                m = build_model(kind, cat, Xtr.shape[1], s)
                m.fit(Xtr, ytr)
                p = m.predict_proba(Xte)[:, 1]
                info["models"][f"{kind}_s{s}"] = {"auc": float(roc_auc_score(yte, p)),
                                                  "acc": float(accuracy_score(yte, p > 0.5))}
                joblib.dump(m, os.path.join(d, f"model_{kind}_s{s}.joblib"))
        json.dump(info, open(os.path.join(d, "info.json"), "w"), indent=1)
        print(ds, "d=%d" % Xtr.shape[1], "%.0fs" % (time.time() - t0),
              {k: round(v["auc"], 3) for k, v in info["models"].items() if k.endswith("s0")}, flush=True)

if __name__ == "__main__":
    main(sys.argv[1:] or DATASETS)
