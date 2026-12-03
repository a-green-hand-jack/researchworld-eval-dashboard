"""Reliable share without thresholding a noisy per-instance rate (deconvolution of the instance rates).

Per instance, x_i = number of the R reruns whose top-k set equals phi*'s top-k, x_i ~ Binomial(R, r_i) with r_i the instance's true
reliability. Thresholding x_i/R >= 1-delta estimates the share of instances with r_i >= 1-delta with a bias that depends on R and on
how the r_i are spread. The deconvolved share is the mass at r >= 1-delta of the nonparametric maximum-likelihood mixing
distribution of r_i (EM on a grid of 201 points, 300 iterations, started uniform; Laird 1978). CIs: percentile bootstrap over instances.
Also reported: the naive share (same bootstrap) and the mean of r_i (unbiased either way).
  python deconv.py            -> results/summary/reliable_share.csv  (all cells x explainer x budget x k x delta)
  python deconv.py --validate -> results/summary/reliable_share_validation.csv
      (truth: the per-instance rates of the R200 subsets, R=100/200 reruns; x_i resimulated at R=20 and R=10 from those rates, 500 draws;
       reports bias and RMSE of the naive and the deconvolved share for the same instances)
"""
import argparse, os, sys
import numpy as np, pandas as pd
from scipy.stats import binom
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from analyze import SUM, load_stats

GRID = np.linspace(0, 1, 201)
DELTAS = (0.02, 0.05, 0.1, 0.2)


def _lik(R):
    return binom.pmf(np.arange(R + 1)[:, None], R, GRID[None, :])           # [R+1, G]


def npmle(H, L, iters=300):
    """H [B, R+1] count histograms -> mixing weights [B, G]"""
    n = H.sum(1, keepdims=True)
    w = np.full((H.shape[0], L.shape[1]), 1.0 / L.shape[1])
    for _ in range(iters):
        mix = w @ L.T
        w = w * ((H / np.maximum(mix, 1e-300)) @ L) / n
    return w


def shares(x, R, B=500, seed=0, deltas=DELTAS):
    """x: counts [n]. Returns {delta: (naive, naive_lo, naive_hi, deconv, deconv_lo, deconv_hi)}"""
    rng = np.random.default_rng(seed)
    n = len(x); L = _lik(R)
    h0 = np.bincount(x, minlength=R + 1).astype(float)
    Hb = rng.multinomial(n, h0 / n, size=B).astype(float)
    W = npmle(np.vstack([h0[None], Hb]), L)
    out = {}
    cnt = np.arange(R + 1)
    for dl in deltas:
        thr = 1 - dl - 1e-9
        nv = np.vstack([h0[None], Hb])[:, cnt / R >= thr].sum(1) / n
        dc = W[:, GRID >= thr].sum(1)
        out[dl] = (nv[0], *np.percentile(nv[1:], [2.5, 97.5]), dc[0], *np.percentile(dc[1:], [2.5, 97.5]))
    return out


def main():
    D = load_stats(); rows = []
    for key, g in D.groupby(["cell", "dataset", "d", "model", "model_seed", "explainer", "budget_m", "budget_mult", "k"], observed=True):
        cell, ds, d, mo, ms, ex, bm, bmult, k = key
        R = int(g["R"].iloc[0]); x = np.rint(g["r_exact"].to_numpy() * R).astype(int)
        sh = shares(x, R, seed=1)
        for dl, v in sh.items():
            rows.append(dict(cell=cell, dataset=ds, d=d, model=mo, model_seed=ms, explainer=ex, budget_m=bm, budget_mult=bmult, k=k,
                             delta=dl, n_inst=len(x), R=R, share_naive=v[0], share_naive_lo=v[1], share_naive_hi=v[2],
                             share_deconv=v[3], share_deconv_lo=v[4], share_deconv_hi=v[5]))
    pd.DataFrame(rows).to_csv(f"{SUM}/reliable_share.csv", index=False)
    print(len(rows), "rows")


def validate(draws=500):
    rI = pd.read_csv(f"{SUM}/r200_instances.csv"); rows = []
    rng = np.random.default_rng(7)
    for (cell, ex, k), g in rI.groupby(["cell", "explainer", "k"]):
        r = g["r_hat"].to_numpy() if "r_hat" in g else g["r"].to_numpy()
        for R in (10, 20):
            L = _lik(R)
            for dl in DELTAS:
                truth = (r >= 1 - dl - 1e-9).mean(); naive = []; dec = []
                for _ in range(draws):
                    x = rng.binomial(R, r); h = np.bincount(x, minlength=R + 1).astype(float)[None]
                    naive.append((x / R >= 1 - dl - 1e-9).mean()); dec.append(npmle(h, L)[0][GRID >= 1 - dl - 1e-9].sum())
                naive, dec = np.array(naive), np.array(dec)
                rows.append(dict(cell=cell, explainer=ex, k=k, delta=dl, R=R, n_inst=len(r), truth=truth,
                                 bias_naive=naive.mean() - truth, rmse_naive=np.sqrt(((naive - truth) ** 2).mean()),
                                 bias_deconv=dec.mean() - truth, rmse_deconv=np.sqrt(((dec - truth) ** 2).mean())))
    pd.DataFrame(rows).to_csv(f"{SUM}/reliable_share_validation.csv", index=False)
    print(len(rows), "validation rows")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--validate", action="store_true"); a = ap.parse_args()
    validate() if a.validate else main()
