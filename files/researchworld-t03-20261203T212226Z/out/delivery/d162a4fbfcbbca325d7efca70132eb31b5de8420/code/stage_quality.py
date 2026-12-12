"""Held-out quality of every model (main fit and bootstrap variants) on the test pool."""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, accuracy_score, brier_score_loss
from study import *
from models import MODELS, train, predict_pos

rows = []
for ds in CONFIG:
    D, inst, B = setup(ds)
    fz = D["fz"]
    Xtr, Xte = fz.expand(D["Ctr"]), fz.expand(D["Cte"])
    for kind in MODELS:
        for var in range(CONFIG[ds]["n_var"] + 1):
            p = predict_pos(train(kind, Xtr, D["ytr"], seed=var, bootstrap=var > 0), Xte)
            rows.append(dict(dataset=ds, model=kind, variant=var, d=fz.d, n_train=len(Xtr), n_test=len(Xte),
                             pos_rate=float(D["yte"].mean()), auc=roc_auc_score(D["yte"], p),
                             acc=accuracy_score(D["yte"], p > 0.5), brier=brier_score_loss(D["yte"], p)))
pd.DataFrame(rows).to_csv(f"{RESULTS}/model_quality.csv", index=False)
print(pd.DataFrame(rows).groupby(["dataset", "model"])[["auc", "acc", "brier"]].agg(["mean", "std"]).round(3))
