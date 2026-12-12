"""Pilot 2 (idea-repo, NOT the study's analysis): full-pool 1-D smoother test of V_r/sigma^2 for f-only.
Out-of-fold (5-fold) isotonic and cubic-spline (5 knots at f quantiles, ridge-free OLS) fits of E[Y|f] vs out-of-fold affine;
V_r/sigma^2 = MSE_affine/MSE_smooth - 1, with a row bootstrap (B=500) over paired out-of-fold squared errors.
Usage: python3 -I feasibility_screen_1d.py DATA_DIR
"""
import sys
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import KFold
from ppi_py.datasets import load_dataset

def oof(f, y, fit):
    out = np.zeros(len(y))
    for tr, te in KFold(5, shuffle=True, random_state=0).split(f):
        out[te] = fit(f[tr], y[tr])(f[te])
    return out

def affine(ftr, ytr):
    b, a = np.polyfit(ftr, ytr, 1); return lambda t: a + b * t
def iso(ftr, ytr):
    m = IsotonicRegression(out_of_bounds="clip").fit(ftr, ytr); return m.predict
def spline(ftr, ytr):
    kn = np.unique(np.quantile(ftr, [.1, .3, .5, .7, .9]))
    B = lambda t: np.column_stack([np.ones_like(t), t, t**2, t**3] + [np.maximum(t - k, 0)**3 for k in kn])
    c = np.linalg.lstsq(B(ftr), ytr, rcond=None)[0]
    return lambda t: B(t) @ c

rng = np.random.default_rng(0)
print("dataset,n,learner,Vr_over_sigma2,ci_lo,ci_hi,Ninf_width_ratio")
for name in ["galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare",
             "census_education", "plankton", "ballots"]:
    d = load_dataset(sys.argv[1] + "/", name)
    Y, f = d["Y"].astype(float), d["Yhat"].astype(float)
    if name in ("census_income",):  # spline numerics: scale f
        s = f.std(); f = f / s; Y = Y / s
    ea = (Y - oof(f, Y, affine)) ** 2
    for ln, fit in [("isotonic", iso), ("spline", spline)]:
        es = (Y - oof(f, Y, fit)) ** 2
        est = ea.mean() / es.mean() - 1
        bs = []
        for _ in range(500):
            i = rng.integers(0, len(Y), len(Y)); bs.append(ea[i].mean() / es[i].mean() - 1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        print(f"{name},{len(Y)},{ln},{est:.4f},{lo:.4f},{hi:.4f},{np.sqrt(1/(1+max(est,0))):.4f}")
