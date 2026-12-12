"""E8: label-only plug-in prediction of the quantile gain (the quantile counterpart of the E5 diagnostic D_hat_n, which is mean-only).

Usage: e8_diag_quantile.py DATASET OUTDIR [R]
For each non-atom quantile row and each (n, N) cell (finite_pop_demo cells skipped) and each of the R E8 draws (same seed streams as e8_ols_quantile.py), from the n labeled pairs only:
q_hat = labeled-sample tau-quantile, yb = 1{Y <= q_hat}, fb = 1{f <= q_hat} (the PPI control variate), D_hat = CV-MSE(best affine function of fb) - CV-MSE(decreasing isotonic of yb on f)
(5 folds, the same folds for both, as pwci.diagnostic.dhat_n), and the predicted width ratio of the ceiling (recalibrated / PPI++-type) at (n, N) via pwci.diagnostic.predicted_ratio with y = yb.
Reported per cell: the median and the 10/90% quantiles of the predicted ratio over draws, the fraction of draws with D_hat > 1.645 se (the rule of the mean diagnostic), the median D_hat.
The plug-in uses the labeled sample's own quantile, not the pool quantile, so it is computable by an analyst.  Writes OUTDIR/e8d_<dataset>.csv.
"""
import os, sys, zlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e8_ols_quantile as e
from e8_matched_quantile import TAUS_OF, fpc_demo
from pwci.data import load, draw
from pwci.calibrators import FastIsotonic, Linear
from pwci.estimators import folds_for
from pwci.diagnostic import predicted_ratio


def plugin(yl, fl, tau, rng, K=5):
    n = len(yl)
    q = np.quantile(yl, tau)
    yb, fb = (yl <= q).astype(float), (fl <= q).astype(float)
    fold = folds_for(n, K, rng)
    pl, pi = np.empty(n), np.empty(n)
    for k in range(K):
        tr, te = fold != k, fold == k
        pl[te] = Linear().fit(fb[tr], yb[tr]).predict(fb[te])
        pi[te] = FastIsotonic().fit(-fl[tr], yb[tr]).predict(-fl[te])
    ll, li = (yb - pl) ** 2, (yb - pi) ** 2
    d = ll - li
    se = d.std(ddof=1) / np.sqrt(n)
    return d.mean(), se, li.mean(), yb.var(ddof=1)


def main(name, outdir, R):
    Y, f, _ = load(name)
    M = len(Y)
    rows = []
    for n, N in e.cells(M):
        if fpc_demo(M, n, N):
            continue
        key = zlib.crc32(f"{name}|quantile|{n}|{N}".encode())
        res = {t: [] for t in TAUS_OF[name]}
        for ch in range(int(np.ceil(R / e.CHUNK))):
            rng = np.random.default_rng(np.random.SeedSequence([e.SEED_BASE, key, ch]))
            for _ in range(min(e.CHUNK, R - ch * e.CHUNK)):
                il, iu = draw(rng, M, n, N)
                seed = int(rng.integers(2 ** 32))
                for tau in res:
                    res[tau].append(plugin(Y[il], f[il], tau, np.random.default_rng(seed)))
        for tau, v in res.items():
            a = np.array(v)
            pr = np.array([predicted_ratio(d, ev, vy, n, N) for d, s, ev, vy in a])
            rows.append(dict(dataset=name, estimand=f"quantile_{tau}", n=n, N=N, n_draws=len(a), pred_ratio_median=np.median(pr), pred_ratio_q10=np.quantile(pr, 0.1),
                             pred_ratio_q90=np.quantile(pr, 0.9), frac_dhat_gt_1645se=float(np.mean(a[:, 0] > 1.645 * a[:, 1])), dhat_median=float(np.median(a[:, 0])),
                             computed_on=f"{name}, labels only (n={n} labeled pairs per draw, N/n={N // n}), {len(a)} E8 draws, 5-fold CV"))
        print(name, n, N, flush=True)
    os.makedirs(outdir, exist_ok=True)
    pd.DataFrame(rows).to_csv(os.path.join(outdir, f"e8d_{name}.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4000)
