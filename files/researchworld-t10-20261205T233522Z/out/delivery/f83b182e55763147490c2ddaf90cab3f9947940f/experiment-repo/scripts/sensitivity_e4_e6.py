"""Post-hoc sensitivity checks beside the pinned E4 (C3) and E6 (C5) verdicts; labeled post hoc in results/README.md.
(1) results/e4_sensitivity.csv: the C3 log-log correlation of predicted vs measured width ratio under looser inclusion rules than the
    pinned one (primary cell, valid coverage in both arms): primary cell regardless of coverage validity; all cells with n>=300 valid in both
    arms; all cells valid in both arms. Interval: bootstrap over predictors (cluster = predictor; the 60 predictors are a fixed constructed
    set, so this describes their spread, not a population); each ratio's own Monte Carlo error is <0.01 and is not propagated.
(2) results/e6_paired_coverage.csv: for every E6 cell with a valid fallback, the paired (same repetition) coverage difference
    selected(S1) - fallback, with a 99.9% interval (source of randomness: the R repetitions), and the family count of cells below zero beyond chance.
Usage: python3 scripts/sensitivity_e4_e6.py   (needs results/e4_spectrum.csv, results/e6_rules.csv and results/raw/e4)"""
import os, glob, sys
import numpy as np, pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
s = pd.read_csv("results/e4_spectrum.csv")
s = s[(s.kind != "control_affine") & s.ratio_predicted_oracle.notna()]
rng = np.random.default_rng(20261210)
out = []
for L in ("spline", "add"):
    g0 = s[s.learner == L]
    variants = {"pinned: primary cell, valid both arms": g0[(g0.primary == 1) & (g0.width_claim_ok == 1)],
                "primary cell, any coverage": g0[g0.primary == 1],
                "all cells n>=300, valid both arms": g0[(g0.n >= 300) & (g0.width_claim_ok == 1)],
                "all cells n>=300, any coverage": g0[g0.n >= 300],
                "all cells, valid both arms": g0[g0.width_claim_ok == 1]}
    for name, g in variants.items():
        if len(g) < 5: out.append(dict(learner=L, variant=name, n_rows=len(g), n_predictors=g.name.nunique())); continue
        x, y = np.log(g.ratio_predicted_oracle.values), np.log(g.ratio_measured.values)
        xl = np.log(g.ratio_predicted_learned.values)
        r = np.corrcoef(x, y)[0, 1]; rl = np.corrcoef(xl, y)[0, 1]
        preds = g.name.unique(); idx = {p: np.where(g.name.values == p)[0] for p in preds}; bs = []
        for _ in range(2000):
            ii = np.concatenate([idx[p] for p in rng.choice(preds, len(preds))])
            bs.append(np.corrcoef(x[ii], y[ii])[0, 1])
        out.append(dict(learner=L, variant=name, n_rows=len(g), n_predictors=len(preds), r_log_oracle=r, lo=np.nanpercentile(bs, 2.5), hi=np.nanpercentile(bs, 97.5),
                        r_log_learned=rl, spearman_oracle=stats.spearmanr(x, y)[0],
                        median_abs_log_err_oracle=np.median(np.abs(y - x)), median_abs_log_err_learned=np.median(np.abs(y - xl))))
pd.DataFrame(out).to_csv("results/e4_sensitivity.csv", index=False); print(pd.DataFrame(out).round(3).to_string())

r6 = pd.read_csv("results/e6_rules.csv"); r6 = r6[(r6.rule == "S1") & (r6.valid_fallback == 1)]
rows = []
for fn in sorted(glob.glob("results/raw/e4/e4_*.npz")):
    z = np.load(fn); names = [str(m) for m in z["names"]]; n, N = int(z["n"]), int(z["N"]); truth = float(z["truth"])
    ds = os.path.basename(fn)[3:].split(f"_{n}_{N}_")[0]
    for fb in ("ppipp", "ppipp_free"):
        k = r6[(r6.name == ds) & (r6.n == n) & (r6.N == N) & (r6.fallback == fb)]
        if not len(k): continue
        th, lo, hi = z["theta"], z["lo_z"], z["hi_z"]; R = len(th)
        rho = th[:, names.index("diag_spline")]; se = ((hi[:, names.index("diag_spline")] - rho) / stats.norm.ppf(0.975)) ** 2
        sw = rho - 1.645 * se > 0; ib, isp = names.index(fb), names.index("pool_spline")
        c = lambda j: (lo[:, j] <= truth) & (truth <= hi[:, j])
        dsel = np.where(sw, c(isp), c(ib)).astype(float) - c(ib).astype(float)
        m, sd = dsel.mean(), dsel.std(ddof=1) / np.sqrt(R); zst = m / sd if sd > 0 else 0.0
        rows.append(dict(name=ds, n=n, N=N, fallback=fb, R=R, share_recalibrate=sw.mean(), cov_fallback=c(ib).mean(), cov_selected=c(ib).mean() + m, diff=m, diff_se=sd,
                         ci999_lo=m - 3.29 * sd, ci999_hi=m + 3.29 * sd, z=zst, below_zero_999=int(m + 3.29 * sd < 0)))
p = pd.DataFrame(rows); p.to_csv("results/e6_paired_coverage.csv", index=False)
for fb, g in p.groupby("fallback"):
    print(fb, "cells", len(g), "paired coverage loss significant (99.9%% two-sided, expected by chance %.2f one-sided):" % (0.0005 * len(g)), int(g.below_zero_999.sum()),
          "| min diff", round(g["diff"].min(), 4), "| mean diff", round(g["diff"].mean(), 4))
    print(g[g.below_zero_999 == 1][["name", "n", "N", "cov_fallback", "cov_selected", "diff", "ci999_lo", "ci999_hi"]].round(4).to_string())
