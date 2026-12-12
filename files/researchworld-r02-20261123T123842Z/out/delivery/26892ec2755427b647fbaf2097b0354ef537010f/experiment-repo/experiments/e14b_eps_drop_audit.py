"""E14b (descriptive): which (image, component) pairs the p-hat >= eps filter of the E5 beta-hat estimator drops, and what
mass they carry. Per predictor and eps: dropped share of pairs; share by predicted class; p-hat quantiles of dropped pairs;
dropped share of the squared-residual mass sum (f-p-hat)^2 and of the Bernoulli-variance term; share of pairs dropped by the
pmax=0.2 cap. Usage: e14b_eps_drop_audit.py CNN_NPZ COUNTS_NPZ OUT_PREFIX"""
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
K = 10
rows, cls = [], []
for name, ph, idx in (("i", P1, np.arange(10000)), ("ii", P2, perm[4000:])):
    p = ph[idx]; f = F[idx]; Mi = M[idx]
    e2 = (f - p) ** 2; bn = f * (1 - f) * (Mi / (Mi - 1))[:, None]
    for eps in (1e-4, 1e-3, 1e-2, 3e-2):
        drop = p < eps; capd = p > 0.2
        d = p[drop]
        rows.append(dict(predictor=name, eps=eps, n_pairs=p.size, share_below_eps=drop.mean(), share_above_pmax=capd.mean(),
                         share_kept=1 - (drop | capd).mean(),
                         dropped_p_q05=np.quantile(d, .05) if d.size else np.nan, dropped_p_q50=np.median(d) if d.size else np.nan,
                         dropped_p_q95=np.quantile(d, .95) if d.size else np.nan,
                         dropped_share_resid_mass=e2[drop].sum() / e2.sum(), dropped_share_bernoulli_mass=bn[drop].sum() / bn.sum(),
                         dropped_share_true_f_positive=(f[drop] > 0).mean() if d.size else np.nan,
                         dropped_share_of_f_mass=f[drop].sum() / f.sum()))
        if eps == 1e-3:
            for k in range(K):
                cls.append(dict(predictor=name, component=k, share_of_class_pairs_dropped=drop[:, k].mean(),
                                share_of_all_dropped=drop[:, k].sum() / max(drop.sum(), 1),
                                mean_f_in_dropped=f[:, k][drop[:, k]].mean() if drop[:, k].any() else np.nan))
pd.DataFrame(rows).to_csv(out + "_summary.csv", index=False); pd.DataFrame(cls).to_csv(out + "_by_class.csv", index=False)
print(pd.DataFrame(rows).round(4).to_string()); print(pd.DataFrame(cls).round(3).to_string())
