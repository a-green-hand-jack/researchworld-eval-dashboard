import sys, numpy as np
sys.path.insert(0, "/work/code")
from simlib import *
rng = np.random.default_rng(3); m = 90; rho = 0.6
Sig = 0.01 * (rho + (1 - rho) * np.eye(m)); Lc = np.linalg.cholesky(Sig)
th = rng.normal(0, 0.02, m)
cov = []; covh = []; w = []; wh = []; err = []
# bootstrap-free hybrid critical value from Gaussian simulation
Z = (Lc @ rng.standard_normal((m, 20000))).T / 0.1
cp = np.quantile(np.abs(Z).max(1), 0.995)
for _ in range(1500):
    X = th + Lc @ rng.standard_normal(m); j = X.argmax()
    lo, hi, med = cond_inference(X, Sig, j); cov.append(lo <= th[j] <= hi); w.append(hi - lo)
    lo, hi, med = cond_inference(X, Sig, j, c_proj=cp); covh.append(lo <= th[j] <= hi); wh.append(hi - lo); err.append(med - th[j])
print("known Sigma, Gaussian: cond cover", np.mean(cov), "width", np.mean(w), "| hybrid cover", np.mean(covh), "width", np.mean(wh), "hybrid med bias", np.mean(err))
