"""E14 (exploratory; does not change the H6a verdict): sensitivity of the CIFAR-10H noise exponent beta-hat_noise (slope of
log sqrt(c_b) on log p-bar_b, c_b the Bernoulli-variance term of the N-decomposition) and of the total-residual exponent at the
full target to the p-hat floor eps, the cap pmax and the number of bins; share of (image, component) pairs dropped; and the
frozen rule-estimator (eps=1e-3, pmax=0.2, 20 bins) applied to the same pairs, for comparison with gamma-hat in e5_conformal.csv.
Usage: e14_beta_noise_sensitivity.py CNN_NPZ COUNTS_NPZ OUT.csv"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import predictor
cnn, cnt_f, out = sys.argv[1:4]
Z = np.load(cnn); C = np.load(cnt_f)["rel"]; M = C.sum(1); F = C / M[:, None]
P1 = np.maximum(Z["probs"].astype(float), 1e-12); P1 /= P1.sum(1, keepdims=True); feat = Z["feat"].astype(float)
rng = np.random.default_rng(2024); perm = rng.permutation(10000)
head = predictor.SoftmaxHead().fit(feat[perm[:4000]], F[perm[:4000]])
P2 = np.maximum(head.predict(feat), 1e-12); P2 /= P2.sum(1, keepdims=True)


def est(ph, f, Mi, eps, pmax, nb, w=None):
    K = ph.shape[1]
    p = ph.ravel(); keep = (p >= eps) & (p <= pmax)
    e2 = ((f - ph) ** 2).ravel(); bn = (f * (1 - f) * (Mi / (Mi - 1))[:, None]).ravel()
    im = np.repeat(np.arange(len(ph)), K)
    p, e2, bn, im = p[keep], e2[keep], bn[keep], im[keep]
    wt = np.ones(len(p)) if w is None else w[im]
    o = np.argsort(p); bid = np.empty(len(p), int)
    for b, ii in enumerate(np.array_split(o, nb)): bid[ii] = b
    cnt = np.bincount(bid, wt, nb); pm = np.bincount(bid, wt * p, nb) / cnt
    a = np.bincount(bid, wt * e2, nb) / cnt; c = np.bincount(bid, wt * bn, nb) / cnt
    x = np.log(pm); xm = np.average(x, weights=cnt)
    sl = lambda y: np.sum(cnt * (x - xm) * (y - np.average(y, weights=cnt))) / np.sum(cnt * (x - xm) ** 2)
    return sl(0.5 * np.log(c)), sl(0.5 * np.log(a)), 1 - keep.mean(), float(np.average(c * (1 / 10 - 1 / M.mean()) / (a + c * (1 / 10 - 1 / M.mean())), weights=cnt))


rows = []
for name, ph, idx in (("i", P1, np.arange(10000)), ("ii", P2, perm[4000:])):
    for eps in (1e-4, 1e-3, 1e-2, 3e-2):
        for pmax in (0.2, 1.0):
            for nb in (10, 20, 40):
                b0 = est(ph[idx], F[idx], M[idx], eps, pmax, nb)
                bs = np.array([est(ph[idx], F[idx], M[idx], eps, pmax, nb, np.bincount(rng.integers(0, len(idx), len(idx)), minlength=len(idx)).astype(float))[:2] for _ in range(100)])
                rows.append(dict(predictor=name, eps=eps, pmax=pmax, nbins=nb, beta_noise=b0[0], beta_noise_lo=np.percentile(bs[:, 0], 2.5),
                                 beta_noise_hi=np.percentile(bs[:, 0], 97.5), beta_full=b0[1], beta_full_lo=np.percentile(bs[:, 1], 2.5),
                                 beta_full_hi=np.percentile(bs[:, 1], 97.5), share_dropped=b0[2], noise_share_N10=b0[3], n_images=len(idx)))
pd.DataFrame(rows).to_csv(out, index=False)
print(pd.DataFrame(rows)[["predictor", "eps", "pmax", "nbins", "beta_noise", "beta_noise_lo", "beta_noise_hi", "beta_full", "share_dropped", "noise_share_N10"]].round(3).to_string())
print("HUTIAN_WAKE: e14 done")
