"""Pilot statistics of a cached matrix: accuracy per configuration, spread of true accuracies, letter bias.
usage: pilot_report.py MATRIX.npz [N_ROWS N_CONFIGS [OUT.json]]
SD(theta_k) is estimated two ways: observed variance minus the paired idiosyncratic-noise variance, and the mean covariance of the
configuration accuracies on random half-splits of the items (no noise model); both are floored at 0."""
import sys, json, numpy as np
sys.path.insert(0, "/hutian/repo/code")
from replay import noise_scale, log_predictor
import os
from configs import config_list, widening_list
z = np.load(sys.argv[1])
nr, kc = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (None, None)   # rows / first configs to use
# ROWS=lo:hi and CFGS=id,id,... (env) select a complete sub-rectangle of a matrix whose blocks are not all computed
# (development configurations hold items 0-999, confirmation configurations items 400-1999)
r0, r1 = (int(v) for v in os.environ["ROWS"].split(":")) if os.environ.get("ROWS") else (0, nr)
ids = [int(v) for v in os.environ["CFGS"].split(",")] if os.environ.get("CFGS") else list(range(kc or z["correct"].shape[1]))
Y = z["correct"][r0:r1][:, ids]; P, K = Y.shape
assert (Y != 255).all()
acc = Y.mean(0)
se2 = (acc * (1 - acc) / P).mean()
sd_obs = acc.std(ddof=1)
# the noise of an accuracy difference across configs is paired; subtract the idiosyncratic-noise variance s^2
s = noise_scale(Y)
sd_theta = np.sqrt(max(sd_obs ** 2 - s ** 2, 0))
best = int(acc.argmax())
cl_all = config_list() + widening_list(); cl = [cl_all[i] for i in ids]
print(f"P={P} K={K} acc range {acc.min():.3f}-{acc.max():.3f}, mean {acc.mean():.3f}; best {cl[best]['name']} {acc[best]:.3f} (x{acc[best]/.1:.1f} chance)")
print(f"SD of observed acc {sd_obs*100:.2f} pt; idiosyncratic noise s {s*100:.2f} pt; corrected SD(theta_k) {sd_theta*100:.2f} pt")
lg = z["logits"][r0:r1][:, ids].astype(np.float32); pred = lg.argmax(2)
H = []
for k in range(K):
    p = np.bincount(pred[:, k], minlength=10) / P; H.append(-(p[p > 0] * np.log(p[p > 0])).sum())
print("pred-letter entropy (nats, max 2.30) per config min/mean", min(H), np.mean(H))
for k in np.argsort(-acc): print(cl[k]["name"], round(float(acc[k]), 3), "ent", round(H[k], 2))
rng = np.random.default_rng(0); cv = []
for _ in range(500):
    p = rng.permutation(P); cv.append(np.cov(Y[p[:P // 2]].mean(0), Y[p[P // 2:]].mean(0))[0, 1])
sd_split = float(np.sqrt(max(np.mean(cv), 0)))
print(f"split-half SD(theta_k) {sd_split*100:.2f} pt (mean half-split covariance {np.mean(cv)*1e4:.2f} pt^2)")
fac = {}
for key in ("instr", "fmt", "demo"):
    fac[key] = {str(v): round(float(np.mean([acc[k] for k in range(K) if cl[k][key] == v]) * 100), 2) for v in sorted({cl[k][key] for k in range(K)})}
print("mean accuracy (pt) by factor level", fac)
# branch statistic (Outline v2.6 section 1b): corrected SD of theta_k with a bootstrap-over-items 90 % CI.
# Resampling items adds a second dose of item noise to the variance of the configuration means (E obs*^2 = obs^2 + s^2) while the
# noise estimate s^2 stays the same, so the resampled statistic is  obs*^2 - 2 s*^2  (centred on the estimate v = obs^2 - s^2,
# checked: bootstrap mean -0.087 vs v -0.079 pt^2 in the pilot); its 5 % and 95 % points, truncated at 0 and square-rooted, are the CI.
def var_corr(Yb, k=1):
    return Yb.mean(0).std(ddof=1) ** 2 - k * noise_scale(Yb) ** 2
v_hat = var_corr(Y)
vs = np.array([var_corr(Y[rng.integers(0, P, P)], 2) for _ in range(1000)])
ci90 = [float(np.sqrt(max(np.percentile(vs, 5), 0)) * 100), float(np.sqrt(max(np.percentile(vs, 95), 0)) * 100)]
tier = "A" if sd_theta * 100 >= 1.5 else "B/C (below 1.5 pt)"
tier = "A" if sd_theta * 100 >= 1.5 else "B/C (below 1.5 pt)"
print(f"corrected SD(theta_k) {sd_theta*100:.2f} pt, bootstrap-over-items 90% CI [{ci90[0]:.2f}, {ci90[1]:.2f}] pt (untruncated variance {v_hat*1e4:.2f} pt^2; estimator truncated at 0); tier {tier}")
if len(sys.argv) > 4:
    json.dump(dict(rows=P, configs=K, acc_min=float(acc.min()), acc_max=float(acc.max()), acc_mean=float(acc.mean()), best=cl[best]["name"], acc_best=float(acc[best]),
                   sd_obs_pt=float(sd_obs * 100), noise_s_pt=float(s * 100), sd_theta_corrected_pt=float(sd_theta * 100), sd_theta_split_half_pt=sd_split * 100, sd_theta_ci90_pt=ci90, var_corrected_untruncated_pt2=float(v_hat * 1e4), tier=tier,
                   pred_letter_entropy_mean=float(np.mean(H)), mean_acc_by_factor=fac), open(sys.argv[4], "w"), indent=1)
