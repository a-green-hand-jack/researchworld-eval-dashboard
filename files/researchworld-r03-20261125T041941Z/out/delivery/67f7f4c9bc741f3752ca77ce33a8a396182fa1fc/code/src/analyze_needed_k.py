"""Q2 / needed-k table: the smallest k that meets a declared RMSE_z tolerance, per board and split, for the Aout design with a calibrated stop.
Tolerances (per-row RMSE_z of the unrevealed benchmarks, tau2 = tol^2): 0.3, 0.4, 0.5, 0.6; split-conformal level 1 - alpha = 0.8 (and 0.9).
 * lofo: per-fold conformal (calibration = the leave-family-out rows of the OTHER folds, finite-sample quantile); k_hat per fold; share of folds that stop
   early (a k <= kmax certifies the tolerance); coverage = share of rows whose error at k_hat meets the tolerance (CI: family-cluster bootstrap over test families).
   Also the board-level certified k (smallest k at which the pooled (1-alpha) quantile of the row errors meets tau2; interval: family-cluster bootstrap of the pool)
   and the hindsight k (smallest k at which the pooled realised mean error meets tau2; not available to an evaluator).
 * temporal: the block-level k_hat of the headline temporal split from stopping_shift_a<alpha>.csv for the rules plain_L (exchangeable conformal) and win_W
   (conformal on pseudo-temporal window residuals: the shift-aware rule), same columns where defined.
Imputers fa and ens.  Output results/tables/needed_k.csv.   python3 src/analyze_needed_k.py [--B 1000]
"""
import argparse, glob, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_stopping_shift import read_block

RAW = "results/raw"
TOLS = [0.3, 0.4, 0.5, 0.6]
BOARDS = ["mteb_eng", "mteb_wide", "olb_mmlu57", "olb_all62", "olb_head6", "olb2_head6", "olb2_sub", "helm_lite", "bcb_complete", "bcb_instruct"]


def fq(v, alpha):
    """finite-sample conformal quantile of v (inf if the level exceeds 1)"""
    n = len(v)
    lev = np.ceil((n + 1) * (1 - alpha)) / n
    return np.inf if lev > 1 else np.quantile(v, lev, method="higher")


ap = argparse.ArgumentParser()
ap.add_argument("--B", type=int, default=1000)
a = ap.parse_args()
rng = np.random.default_rng(0)
out = []
for alpha in [0.2, 0.1]:
    for board in BOARDS:
        p = f"{RAW}/{board}__lofo__z.records.parquet"
        if not os.path.exists(p):
            continue
        for imp in ["fa", "ens"]:
            blk = read_block(p, imp)
            R, fam, ks = blk["R"], blk["fam"], blk["ks"]
            d = pd.read_parquet(p, columns=["fold", "row", "sel", "imp"], filters=[("sel", "==", "Aout"), ("imp", "==", imp)]).drop_duplicates("row")
            fold = d.set_index("row").loc[blk["rows"], "fold"].values
            fams = sorted(set(fam))
            fi = np.array([fams.index(f) for f in fam])
            F = len(fams)
            W = np.stack([np.bincount(rng.integers(0, F, F), minlength=F) for _ in range(a.B)]).astype(float)
            folds = sorted(set(fold))
            q = {f: np.array([fq(R[fold != f, j], alpha) for j in range(len(ks))]) for f in folds}
            for tol in TOLS:
                tau2 = tol ** 2
                kf = {}
                for f in folds:
                    ok = np.where(q[f] <= tau2)[0]
                    kf[f] = ok[0] if len(ok) else -1
                stopped = np.array([kf[f] >= 0 for f in fold])
                kk = np.array([kf[f] for f in fold])
                hit = np.zeros(len(R)); err = np.zeros(len(R))
                for i in range(len(R)):
                    if kk[i] >= 0:
                        hit[i] = R[i, kk[i]] <= tau2
                        err[i] = R[i, kk[i]]
                n_f = np.bincount(fi, weights=stopped.astype(float), minlength=F)
                h_f = np.bincount(fi, weights=hit, minlength=F)
                e_f = np.bincount(fi, weights=err, minlength=F)
                nrow_f = np.bincount(fi, minlength=F).astype(float)
                row = dict(board=board, split="lofo", imp=imp, rule="conformal_loo", alpha=alpha, rmse_tol=tol, tau2=tau2, n_units=len(R), n_fam=F)
                fold_stop = np.mean([kf[f] >= 0 for f in folds])
                row["early_stop_rate"] = fold_stop
                ks_arr = np.array([ks[kf[f]] for f in folds if kf[f] >= 0])
                if len(ks_arr):
                    row["mean_k"] = ks_arr.mean(); row["median_k"] = float(np.median(ks_arr))
                    row["coverage"] = h_f.sum() / n_f.sum()
                    bs = (W @ h_f) / np.maximum(W @ n_f, 1)
                    row["cov_lo"], row["cov_hi"] = np.percentile(bs, [2.5, 97.5])
                    row["realised_rmse_z"] = np.sqrt(e_f.sum() / n_f.sum())
                    row["nominal"] = 1 - alpha
                    row["early_stop_rows"] = n_f.sum() / nrow_f.sum()
                # hindsight and board-level certified k
                mean_r = R.mean(0)
                ok = np.where(mean_r <= tau2)[0]
                row["hindsight_k"] = ks[ok[0]] if len(ok) else np.nan
                qa = np.array([fq(R[:, j], alpha) for j in range(len(ks))])
                ok = np.where(qa <= tau2)[0]
                row["k_cert"] = ks[ok[0]] if len(ok) else np.nan
                kb = []
                for b in range(a.B):
                    w = W[b][fi]
                    # weighted (1-alpha) quantile of each column, with the test point at +inf
                    kcb = np.nan
                    for j in range(len(ks)):
                        o = np.argsort(R[:, j]); cw = np.cumsum(w[o])
                        need = (1 - alpha) * (w.sum() + w[w > 0].mean())
                        jj = np.searchsorted(cw, need - 1e-12)
                        if jj < len(o) and R[o[jj], j] <= tau2:
                            kcb = ks[j]; break
                    kb.append(kcb)
                kb = np.array(kb, float)
                row["k_cert_share_none"] = float(np.isnan(kb).mean())
                if (~np.isnan(kb)).any():
                    row["k_cert_lo"], row["k_cert_hi"] = np.nanpercentile(kb, [2.5, 97.5])
                out.append(row)
        print(alpha, board, "done", flush=True)
# temporal rows from the shift analysis
for alpha in [20, 10]:
    f = f"results/tables/stopping_shift_a{alpha}.csv"
    if not os.path.exists(f):
        continue
    s = pd.read_csv(f)
    s = s[(s.block == "B1_temporal") & s.rule.isin(["plain_L", "win_W", "win_WW1"]) & s.imp.isin(["fa", "ens"])]
    s = s[np.isclose(np.sqrt(s.tau2), [min(TOLS, key=lambda t: abs(t - np.sqrt(x))) for x in s.tau2], atol=1e-6)]
    for _, r in s.iterrows():
        out.append(dict(board=r.board, split="temporal", imp=r.imp, rule=r.rule, alpha=r.alpha, rmse_tol=round(float(np.sqrt(r.tau2)), 3), tau2=r.tau2,
                        n_units=r.n_test, n_fam=r.n_fam_test, early_stop_rate=r.stop, mean_k=r.k_hat, median_k=r.k_hat, coverage=r.get("coverage"),
                        cov_lo=r.get("cov_lo"), cov_hi=r.get("cov_hi"), realised_rmse_z=np.sqrt(r.err_over_tau2 * r.tau2) if r.stop else np.nan,
                        nominal=1 - r.alpha, hindsight_k=r.hindsight_k, k_cert=r.k_hat, k_cert_lo=r.get("k_lo"), k_cert_hi=r.get("k_hi"),
                        k_cert_share_none=1 - r.stop_rate_boot))
pd.DataFrame(out).to_csv("results/tables/needed_k.csv", index=False)
print(len(out))
