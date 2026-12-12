import sys, time; sys.path.insert(0, "/hutian/repo/src")
import numpy as np, data, models
from sklearn.model_selection import train_test_split
for dn in ["german", "pima", "gmsc", "acs"]:
    D = data.load(dn)
    Xtr, Xte, ytr, yte = train_test_split(D.X, D.y, test_size=0.3, random_state=0, stratify=D.y)
    if len(Xtr) > 20000: Xtr, ytr = Xtr[:20000], ytr[:20000]
    Xte, yte = Xte[:10000], yte[:10000]
    for mn, M in models.MODELS.items():
        t = time.time(); m = M(Xtr, ytr, D.card, seed=0); tt = time.time() - t
        a = models.auc(m, Xte, yte)
        Xb = np.tile(Xte[:100], (2000, 1))  # 2e5 rows
        t = time.time(); m(Xb); tp = time.time() - t
        print(f"{dn:7s} {mn:4s} d={D.d} AUC={a:.3f} fit={tt:.1f}s predict2e5rows={tp:.2f}s", flush=True)
