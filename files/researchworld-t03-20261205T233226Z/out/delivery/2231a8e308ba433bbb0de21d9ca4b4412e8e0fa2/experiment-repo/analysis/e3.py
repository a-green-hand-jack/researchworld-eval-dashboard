"""E3: predict the operating point from sigma at the smallest usable budget (DESIGN 7.3). usage: e3.py [cell ...] -> results/e3_prediction.csv, results/e3_rate.csv
Pilot budget m0 = smallest grid budget with >= d pairs. sigma_ab(m0) of the signed difference s_a*phi_a - s_b*phi_b between the exact-ranked features a,b
(top1: ranks 1,2; topk3: ranks 3,4) = SD over the 100 repeats at m0 ('oracle'), or the median over repeats of sqrt(se_a^2+se_b^2) of one run ('inrun', ks_cl and perm only,
covariance between the two features ignored); sign: sigma_i per eligible feature. "inrun_split": median over repeats of |difference between the two half-run estimates|/2/0.6745 (all estimators, DESIGN 7.4). Scaled to budget m by (n_pairs(m0)/n_pairs(m))^(1/2). Predicted reliability:
top1/topk3 Phi(gap/sigma), sign mean_i Phi(|phi*_i|/sigma_i). Predicted operating point = smallest grid budget (> or = m0 only) with share(pred>=tau)>=0.90, tau=0.9.
Measured operating point: same rule on the measured r_i. Not reached = censored; error = log2(m_pred/m_op) in doublings (NaN if either side not reached; flags kept)."""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from scipy.stats import norm
from summarize import inst_reliability

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.environ.get("SHAPSTAB_OUT", os.path.join(os.path.dirname(__file__), "..", "results"))
NAME = {"ks": "kernel_paired", "ks_cl": "kernel_paired_cl", "perm": "permutation_antithetic"}
TAU = 0.9
SIGN_EPS = 0.05


def first_ok(share, valid):
    ok = (share >= 0.90) & valid
    return int(ok.argmax()) if ok.any() else -1


def main(cells):
    rows, rate = [], []
    for cell in cells:
        ds, model = cell.split("_")
        z = np.load(f"{WORK}/runs/{cell}.npz"); sc = np.load(f"{WORK}/scores/{cell}.npz")
        PHI = z["PHI"][:100].astype(np.float64); d = PHI.shape[1]; budgets = z["budgets"]
        order = np.argsort(-np.abs(PHI), axis=1, kind="stable"); sgn = np.sign(PHI)
        aabs = np.take_along_axis(np.abs(PHI), order, 1)
        gap = {"top1": aabs[:, 0] - aabs[:, 1], "topk3": aabs[:, 2] - aabs[:, 3]}
        pairs = {"top1": (order[:, 0], order[:, 1]), "topk3": (order[:, 2], order[:, 3])}
        elig = np.abs(PHI) >= SIGN_EPS * np.abs(PHI).max(1, keepdims=True)
        for e in ("ks", "ks_cl", "perm"):
            n = z[f"{e}_n"]; i0 = int(np.argmax(n >= d)); 
            if n[i0] < d:
                continue
            phi = z[f"{e}_phi"][:100].astype(np.float64)               # (100, R, B, d)
            ii = np.arange(100)
            # rate check: slope of log sd(phi_1 - phi_2 signed) on log n over budgets with >= 8 pairs
            use = [b for b in range(len(n)) if n[b] >= 8]
            sd_b = []
            for b in use:
                a_, b_ = pairs["top1"]
                diff = sgn[ii, a_][:, None] * phi[ii, :, b, a_].reshape(100, -1) - sgn[ii, b_][:, None] * phi[ii, :, b, b_].reshape(100, -1)
                sd_b.append(diff.std(1, ddof=1))
            sd_b = np.array(sd_b)                                        # (nb, 100)
            slopes = np.array([np.polyfit(np.log(n[use]), np.log(np.maximum(sd_b[:, i], 1e-300)), 1)[0] for i in range(100)])
            rate.append(dict(dataset=ds, model=model, estimator=NAME[e], n_budgets_used=len(use), slope_median=float(np.median(slopes)),
                             slope_q25=float(np.percentile(slopes, 25)), slope_q75=float(np.percentile(slopes, 75))))
            srcs = ["oracle", "inrun_split"] + (["inrun"] if e != "ks" else [])
            h1 = z[f"{e}_h1"][:100].astype(np.float64); h2 = z[f"{e}_h2"][:100].astype(np.float64)
            for claim in ("top1", "topk3", "sign"):
                ckey = {"top1": "top1", "topk3": "top3set", "sign": "sign"}[claim]
                r = inst_reliability(sc[f"{ckey}__{e}"], ckey)[:100]
                valid = ~np.isnan(r).all(0)
                op_m = first_ok((r >= TAU).mean(0), valid)
                for src in srcs:
                    pred = np.full((100, len(n)), np.nan)
                    if claim == "sign":
                        if src == "oracle":
                            sig0 = phi[:, :, i0, :].std(1, ddof=1)       # (100, d)
                        elif src == "inrun_split":
                            sig0 = np.median(np.abs(h1[:, :, i0, :] - h2[:, :, i0, :]), axis=1) / 2.0 / 0.6745
                        else:
                            sig0 = np.median(z[f"{e}_se"][:100, :, i0, :].astype(np.float64), axis=1)
                        zz = np.abs(PHI) / np.maximum(sig0, 1e-300)
                        for b in range(len(n)):
                            if n[b] == 0: continue
                            s = sig0 * np.sqrt(n[i0] / n[b])
                            p = norm.cdf(np.abs(PHI) / np.maximum(s, 1e-300))
                            pred[:, b] = np.array([p[i, elig[i]].mean() for i in range(100)])
                    else:
                        a_, b_ = pairs[claim]
                        if src == "oracle":
                            dif = sgn[ii, a_][:, None] * phi[ii, :, i0, a_] - sgn[ii, b_][:, None] * phi[ii, :, i0, b_]
                            sig0 = dif.std(1, ddof=1)
                        elif src == "inrun_split":
                            dh = sgn[ii, a_][:, None] * (h1[ii, :, i0, a_] - h2[ii, :, i0, a_]) - sgn[ii, b_][:, None] * (h1[ii, :, i0, b_] - h2[ii, :, i0, b_])
                            sig0 = np.median(np.abs(dh), axis=1) / 2.0 / 0.6745
                        else:
                            se = z[f"{e}_se"][:100, :, i0, :].astype(np.float64)
                            sig0 = np.median(np.sqrt(se[ii, :, a_] ** 2 + se[ii, :, b_] ** 2), axis=1)
                        for b in range(len(n)):
                            if n[b] == 0: continue
                            pred[:, b] = norm.cdf(gap[claim] / np.maximum(sig0 * np.sqrt(n[i0] / n[b]), 1e-300))
                    ok = np.arange(len(n)) >= i0
                    op_p = first_ok((pred >= TAU).mean(0), ok & valid)
                    mo = float(budgets[op_m]) if op_m >= 0 else np.nan; mp = float(budgets[op_p]) if op_p >= 0 else np.nan
                    # measured r_i vs predicted r_i at the budget grid: mean absolute error over instances and budgets >= m0
                    mae = float(np.nanmean(np.abs(pred[:, ok] - r[:, ok])))
                    rows.append(dict(dataset=ds, model=model, estimator=NAME[e], claim=claim, sigma_source=src, tau=TAU, m0=int(budgets[i0]), n_pairs_m0=int(n[i0]),
                                     op_measured=mo, op_predicted=mp, op_measured_reached=op_m >= 0, op_predicted_reached=op_p >= 0,
                                     log2_error=float(np.log2(mp / mo)) if (op_m >= 0 and op_p >= 0) else np.nan,
                                     op_measured_at_or_below_m0=bool(op_m >= 0 and op_m <= i0), mae_instance_reliability=mae))
    os.makedirs(OUT, exist_ok=True)
    R = pd.DataFrame(rows); S = pd.DataFrame(rate)
    R.to_csv(f"{OUT}/e3_prediction.csv", index=False); S.to_csv(f"{OUT}/e3_rate.csv", index=False)
    return R, S


if __name__ == "__main__":
    cells = sys.argv[1:] or sorted(os.path.basename(f)[:-4] for f in glob.glob(f"{WORK}/scores/*.npz"))
    R, S = main(cells)
    pd.set_option("display.width", 220)
    print(R.groupby(["estimator", "claim", "sigma_source"]).log2_error.agg(["median", "min", "max", "count"]).round(2))
    print(R.assign(w1=R.log2_error.abs() <= 1).groupby(["estimator", "claim", "sigma_source"]).w1.mean().round(2))
    print(S.groupby("estimator").slope_median.agg(["median", "min", "max"]).round(3))
