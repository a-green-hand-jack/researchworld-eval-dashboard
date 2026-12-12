"""Two estimators on the SAME ridge fit and OUR draws: (a) `aipw_bpcode`: benchpred's own AIPW arithmetic;
(b) `aipw_eq3`: the estimator as the starter paper writes it (its Eq. 3: mean_C(y) + N_rest/N * (mean_rest(yhat) - mean_C(yhat))).
They differ: the benchpred code returns mean_rest(yhat) + N_rest/N * mean_C(y - yhat), and with a fitted intercept the in-sample
residual mean is 0, so it returns the mean prediction on the unsampled items only (it drops the sampled items' own outcomes).
benchpred's own AIPW arithmetic (benchpred/aipw.py, AIPWPred.predict) applied to OUR draws of the uniform design (same item sets as
the `random` method of run_outer.py, common random numbers).  Purpose: isolate what differs between the benchpred AIPW and our
cross-fitted AIPW-type re-implementation (`aipw_pub`): harness (draws, split) vs estimator.  benchpred code: sklearn Ridge(alpha=10)
fitted on the sampled items (features = source outcomes), correction term = mean in-sample residual / (1 + n/N_rest), plus the mean
prediction on the N_rest unsampled items.  Output results/outer_bpcode/<bench>_<split>_n<n>.npz (same layout as outer_refs)."""
import sys, argparse, os, json, time
sys.path.insert(0, "src")
import numpy as np
from sklearn.linear_model import Ridge
from bpexp import data, core, configs
ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--split", default="extrapolation")
ap.add_argument("--n", type=int, default=50); ap.add_argument("--R", type=int, default=1000)
ap.add_argument("--split_seed", type=int, default=0); ap.add_argument("--out", default="results/outer_bpcode")
a = ap.parse_args()
Y, models = data.load(a.bench)
S, T = data.split(Y, a.split, a.split_seed)
si = core.SourceInfo(Y[S]); Yt = Y[T].astype(np.float64); N = Y.shape[1]
des, _ = configs.build(si, dict(pred="none", H=1, c=1.0), a.n)
key = (a.bench, "outer", a.n, a.split, a.split_seed)
idx = des.draw(a.R, core.sample_rng(*key, des.key))
X = Y[S].T.astype(np.float64)                                       # (N, Ms)
Xsum = X.sum(0)
est = np.empty((len(T), a.R)); est3 = np.empty((len(T), a.R)); corr_abs = np.empty(a.R)
t0 = time.time()
for r in range(a.R):
    I = idx[r]
    Nr = N - len(I)
    rg = Ridge(alpha=10).fit(X[I], Yt[:, I].T)                       # multi-output == separate fits (same X, same alpha)
    resid = Yt[:, I].T - rg.predict(X[I])
    mean_rest = (Xsum - X[I].sum(0)) / Nr                             # mean of the unsampled items' features
    pred_rest = mean_rest @ rg.coef_.T + rg.intercept_                # mean prediction on the unsampled items (linear model)
    est[:, r] = resid.mean(0) / (1 + len(I) / Nr) + pred_rest
    pred_in = (Yt[:, I].T - resid).mean(0)                            # mean in-sample prediction on the sampled items
    est3[:, r] = Yt[:, I].mean(1) + (Nr / N) * (pred_rest - pred_in)
    corr_abs[r] = np.abs(resid.mean(0)).max()
truth = Yt.mean(1)
out = dict(models=np.array(models)[T], truth=truth, best_src=si.best_acc)
for k, e, cfg in (("aipw_bpcode", est, dict(code="benchpred.aipw.AIPWPred.predict", alpha=10, design="uniform SRS")),
                  ("aipw_eq3", est3, dict(code="starter paper Eq. 3 with the same in-sample ridge (alpha=10)", design="uniform SRS"))):
    err = e - truth[:, None]
    out[f"{k}/rmse"] = np.sqrt((err ** 2).mean(1)); out[f"{k}/mae"] = np.abs(err).mean(1); out[f"{k}/bias"] = err.mean(1)
    out[f"{k}/est"] = e.astype(np.float32); out[f"{k}/cfg"] = json.dumps(cfg)
out["aipw_bpcode/max_abs_mean_residual"] = np.float64(corr_abs.max())
os.makedirs(a.out, exist_ok=True)
np.savez_compressed(f"{a.out}/{a.bench}_{a.split}{a.split_seed if a.split=='interpolation' else ''}_n{a.n}.npz", **out)
print(a.bench, "meanRMSE bpcode=%.4f eq3=%.4f" % (out["aipw_bpcode/rmse"].mean(), out["aipw_eq3/rmse"].mean()), "max|mean in-sample residual|=%.2e" % corr_abs.max(), "t=%.0fs" % (time.time() - t0), flush=True)
