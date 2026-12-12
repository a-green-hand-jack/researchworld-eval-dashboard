"""Feasibility screen (idea-repo pilot, NOT the study's analysis).
Per dataset: distinct values of f and Y, and the CV estimate of V_r/sigma^2 = MSE_affine/MSE_cv - 1,
i.e. the N->inf width ratio sqrt(MSE_cv/MSE_affine) of the efficient vs PPI++ interval
(exact formulas: see Brief). g is fit out-of-fold (5-fold), never in-sample.
Usage: python3 feasibility_screen.py DATA_DIR
"""
import sys
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as H
from sklearn.model_selection import KFold
from ppi_py.datasets import load_dataset

rng = np.random.default_rng(0)
CAP = 60000

def cv_mse(F, y, reps=1):
    out = np.zeros(len(y))
    for tr, te in KFold(5, shuffle=True, random_state=0).split(F):
        m = H(max_iter=200, learning_rate=0.1, min_samples_leaf=20).fit(F[tr], y[tr])
        out[te] = m.predict(F[te])
    return np.mean((y - out) ** 2)

def affine_mse(f, y):
    out = np.zeros(len(y))
    for tr, te in KFold(5, shuffle=True, random_state=0).split(f):
        b, a = np.polyfit(f[tr], y[tr], 1)
        out[te] = a + b * f[te]
    return np.mean((y - out) ** 2)

D = sys.argv[1]
sets = {"galaxies": None, "forest": None, "alphafold": ["phosphorylated", "ubiquitinated", "acetylated"],
        "gene_expression": None, "census_income": "X", "census_healthcare": "X", "census_education": "X",
        "plankton": None, "ballots": None}
print("dataset,feat,n,distinct_f,distinct_y,var_y,corr,mse_affine,mse_cv,Vr_over_sigma2,Ninf_width_ratio")
for name, ex in sets.items():
    d = load_dataset(D + "/", name)
    Y, f = d["Y"].astype(float), d["Yhat"].astype(float)
    idx = rng.permutation(len(Y))[:CAP]
    Y, f = Y[idx], f[idx]
    feats = {"f": f[:, None]}
    if ex == "X":
        feats["f+X"] = np.c_[f, d["X"][idx]]
    elif ex:
        feats["f+PTM"] = np.c_[f] if False else np.c_[f, *[d[k][idx] for k in ex]]
    ma = affine_mse(f, Y)
    for k, F in feats.items():
        mc = cv_mse(F, Y)
        print(f"{name},{k},{len(Y)},{len(np.unique(f))},{len(np.unique(Y))},{Y.var():.5g},{np.corrcoef(Y,f)[0,1]:.4f},{ma:.5g},{mc:.5g},{ma/mc-1:.4f},{np.sqrt(mc/ma):.4f}")
