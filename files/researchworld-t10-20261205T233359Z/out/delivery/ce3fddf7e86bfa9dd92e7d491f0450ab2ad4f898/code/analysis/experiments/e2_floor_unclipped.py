"""E2 follow-up (experiment-repo#13, from internal-review): the mean floor WITHOUT the clip eta2 = max(eta2_iso, eta2_bin, r2) of e2_floor.py.
Per supplied set (pool functionals, no repeated sampling; folds and resamples as in e2_floor.py): with eta_hat = max(cross-fitted isotonic, cross-fitted 50-bin) eta2,
  d = eta_hat - r2          (may be negative: both are estimates, eta_hat is lower-biased by its cross-fitting cost)
  d_iso = eta2_iso - r2
the paired pool bootstrap (the same resample and the same folds for r2 and eta2) gives the CI of d; rho = sqrt((1 - kappa (r2 + d)) / (1 - kappa r2)) unclipped (> 1 when d < 0)
and 1 - rho, the gap, at kappa = 1 and kappa = N/(n+N) for n = 200, N = 2000.
Resolution: the same statistic under a TRUE linear E[Y|f] (Y* = a + b f + s e, e the residuals of the linear fit, s random signs, so heteroskedasticity is kept):
its mean is the downward bias of d_hat when the gap is zero, and its spread says what d_hat cannot tell from zero.
  d_up95        = 95th percentile of the bootstrap d (one-sided 95% upper limit of d, not adjusted)
  d_up95_adj    = d_up95 - null_mean (adds back the bias that the estimator has at a zero gap; approximate, since the bias at d > 0 may differ)
  gap_up95(_adj)= 1 - rho at d = max(d_up95(_adj), 0), the upper limit of the gap 1 - rho (the share of PPI++'s width an oracle control could remove)
  resolved_gap_adj = the same gap at d = null 95th percentile - null_mean: the smallest gap that d_hat can tell from zero at this pool size.
-> results/e2_unclipped_parts/<set>.pkl; with no argument merges to results/e2_floor_unclipped.csv.   usage: e2_floor_unclipped.py [set ...]"""
import os, sys, pickle, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from calppi.paths import RESULTS
from calppi.data import pool, PPI_SETS
import importlib.util
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "e2_floor.py")).read().split("import pickle, os")[0]
ns = {"__file__": os.path.join(os.path.dirname(os.path.abspath(__file__)), "e2_floor.py")}
exec(compile(src, "e2_floor_head", "exec"), ns)   # cf_eta2, stats_of (the functions of e2_floor.py, unchanged)
cf_eta2, stats_of = ns["cf_eta2"], ns["stats_of"]
KAP = {"1": 1.0, "n=200,N=2000": 2000 / 2200}
PARTS = os.path.join(RESULTS, "e2_unclipped_parts")


def rho(r2, d, k):
    return np.sqrt((1 - k * (r2 + d)) / (1 - k * r2))


def dstat(f, Y, kb, rng, grp=None):
    r2 = np.corrcoef(Y, f)[0, 1] ** 2
    ei, eb = cf_eta2(f, Y, kb, rng, grp)
    return r2, ei, eb


if __name__ == "__main__" and not sys.argv[1:]:
    rows = []
    for nm in PPI_SETS:
        rows += pickle.load(open(os.path.join(PARTS, f"{nm}.pkl"), "rb"))
    pd.DataFrame(rows).to_csv(os.path.join(RESULTS, "e2_floor_unclipped.csv"), index=False)
    pd.set_option("display.width", 250)
    print(pd.DataFrame(rows).filter(regex="dataset|setting|^d_hat$|d_lo|d_up95$|null_mean|resolved|gap_up95").round(4).to_string())
    sys.exit()
os.makedirs(PARTS, exist_ok=True)
for nm in sys.argv[1:]:
    rng = np.random.default_rng(1000 + PPI_SETS.index(nm))
    Y, f = pool(nm); M = len(Y)
    kb = 20 if M < 3000 else 10 if M < 100000 else 5
    nboot = 200 if M < 100000 else 40
    r2, ei, eb = dstat(f, Y, kb, rng)
    bs = []
    for b in range(nboot):
        i = rng.integers(0, M, M)
        bs.append(dstat(f[i], Y[i], kb, rng, i))
    bs = np.array(bs); dB = np.maximum(bs[:, 1], bs[:, 2]) - bs[:, 0]; dI = bs[:, 1] - bs[:, 0]
    # null: true linear E[Y|f]
    A = np.vstack([np.ones(M), f]).T; coef = np.linalg.lstsq(A, Y, rcond=None)[0]; fit = A @ coef; res = Y - fit
    nn = []
    for b in range(nboot):
        Ys = fit + res * rng.choice([-1.0, 1.0], M)
        rr, a1, a2 = dstat(f, Ys, kb, rng)
        nn.append(max(a1, a2) - rr)
    nn = np.array(nn)
    d = max(ei, eb) - r2
    out = []
    for kn, k in KAP.items():
        d_up = np.quantile(dB, .95); d_up_adj = d_up - nn.mean(); d_res = np.quantile(nn, .95) - nn.mean()
        out.append(dict(dataset=nm, pool=M, setting=kn, kappa=k, folds=kb, boot=nboot, r2=r2, eta2_iso=ei, eta2_bin=eb, d_hat=d, d_iso=ei - r2,
                        d_lo=np.quantile(dB, .025), d_hi=np.quantile(dB, .975), d_iso_lo=np.quantile(dI, .025), d_iso_hi=np.quantile(dI, .975),
                        d_up95=d_up, null_mean=nn.mean(), null_sd=nn.std(ddof=1), null_p95=np.quantile(nn, .95), d_up95_adj=d_up_adj,
                        rho_unclipped=rho(r2, d, k), rho_lo=np.quantile(rho(bs[:, 0], dB, k), .025), rho_hi=np.quantile(rho(bs[:, 0], dB, k), .975),
                        gap_hat=1 - rho(r2, d, k), gap_up95=1 - rho(r2, max(d_up, 0), k), gap_up95_adj=1 - rho(r2, max(d_up_adj, 0), k),
                        resolved_gap_adj=1 - rho(r2, max(d_res, 0), k)))
    pickle.dump(out, open(os.path.join(PARTS, f"{nm}.pkl"), "wb"))
    print(nm, M, round(d, 5), round(nn.mean(), 5), flush=True)
