import sys, time; sys.path.insert(0, "/hutian/repo/src")
import numpy as np, data, models, shapley as S
from sklearn.model_selection import train_test_split
dn = sys.argv[1]; mn = sys.argv[2]
D = data.load(dn)
Xtr, Xte, ytr, yte = train_test_split(D.X, D.y, test_size=0.3, random_state=0, stratify=D.y)
Xtr, ytr = Xtr[:20000], ytr[:20000]
m = models.MODELS[mn](Xtr, ytr, D.card, seed=0)
bg = Xtr[np.random.RandomState(1).choice(len(Xtr), 100, replace=False)]
x = Xte[0]
cf = models.Counted(m)
t = time.time()
if D.d <= 12:
    ex = S.exact_enum(cf, x, bg); print("exact rows", cf.rows, "time", time.time() - t)
else:
    ex = None
if mn == "lr": ref = S.lr_closed_form(m, x, bg)
elif mn in ("rf", "xgb"): ref = S.tree_shap(m, x, bg)
else: ref = ex
print("ref  ", np.round(ref, 4)); 
if ex is not None: print("enum ", np.round(ex, 4), "maxabs diff ref-enum", np.abs(ref - ex).max())
for name, fn in [("own paired", lambda c, r: S.kernel_own(c, x, bg, 512, r, True)),
                 ("own iid", lambda c, r: S.kernel_own(c, x, bg, 512, r, False)),
                 ("perm", lambda c, r: S.permutation_own(c, x, bg, 512, r)),
                 ("lib default", lambda c, r: S.shap_lib(c, x, bg, 512, 0)),
                 ("lib l1off", lambda c, r: S.shap_lib(c, x, bg, 512, 0, l1_reg=False))]:
    cf = models.Counted(m); t = time.time(); phi = fn(cf, np.random.default_rng(0))
    print(f"{name:12s} rows={cf.rows} t={time.time()-t:.2f}s sum={phi.sum():.4f} err_L2={np.linalg.norm(phi-ref)/np.linalg.norm(ref):.3f}")
