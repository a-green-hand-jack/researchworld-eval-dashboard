"""Table T1 inputs: dataset sizes and, per (model, model seed), test AUC / accuracy of the explained models.
Reads the tabulation cache (auc/acc were computed on the full 30% test split).  Output: results/datasets_models.csv"""
import argparse, glob, os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.common import DATASETS, split

ap = argparse.ArgumentParser()
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--out", default="results/datasets_models.csv")
a = ap.parse_args()
rows = []
for ds in DATASETS:
    files = sorted(glob.glob(f"{a.cache}/{ds}_s*_*.npz"))
    if not files:
        continue
    sp = split(ds, 0)
    X, y = sp["X"], sp["y"]
    for f in files:
        z = np.load(f)
        seed, model = os.path.basename(f)[len(ds) + 1:-4].split("_")
        rows.append(dict(dataset=ds, model=model, model_seed=int(seed[1:]), n_total=len(X), d=X.shape[1], pos_rate=y.mean(),
                         n_categorical=len(sp["cat"]), n_train=len(sp["tr"]), n_test=len(sp["te"]),
                         n_explained=len(z["inst"]), background_size=len(z["bg"]), test_auc=float(z["auc"]), test_acc=float(z["acc"])))
pd.DataFrame(rows).sort_values(["dataset", "model", "model_seed"]).to_csv(a.out, index=False, float_format="%.5g")
print(len(rows))
