"""Per-cell summaries of a repeated-draw run (coverage with MC interval, mean width, paired width ratios, matched-coverage width)."""
import numpy as np
from scipy import stats
from . import sim

NOMINAL = 0.95


def mc_ci(p, R, z=1.96):
    """Wilson interval for an empirical coverage p over R draws."""
    c = (p + z * z / (2 * R)) / (1 + z * z / R)
    h = z * np.sqrt(p * (1 - p) / R + z * z / (4 * R * R)) / (1 + z * z / R)
    return c - h, c + h


def tstat(est, se, th):
    """|est - truth| / se with 0/0 := 0 and x/0 := inf (a degenerate interval that misses counts as a miss)."""
    e = np.abs(est - th)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(se > 0, e / se, np.where(e > 0, np.inf, 0.0))


def cell_rows(res, methods, n, N, ref="ppipp", seed=0, meta=None, nominal_sweep=True):
    """rows: one per (method, interval_type); mrows: Wald coverage/width at nominal levels; w: dict of per-draw widths."""
    meta = meta or {}
    th = res["theta"]
    R = len(th)
    w = {}
    for m, _, cons in methods:
        for c in cons:
            w[(m, c)] = res[f"{m}|{c}_hi"] - res[f"{m}|{c}_lo"]
    rows, mrows = [], []
    for m, _, cons in methods:
        est, se = res[f"{m}|est"], res[f"{m}|se"]
        cq = np.quantile(tstat(est, se, th), NOMINAL)
        for c in cons:
            lo, hi = res[f"{m}|{c}_lo"], res[f"{m}|{c}_hi"]
            cov = ((lo <= th) & (th <= hi)).mean()
            clo, chi = mc_ci(cov, R)
            ref_c = c if (ref, c) in w else "wald"
            ratio, rlo, rhi = sim.paired_ratio_ci(w[(m, c)], w[(ref, ref_c)], B=1000, seed=seed)
            rows.append(dict(**meta, method=m, interval_type=c, n=n, N=N, N_over_n=N // n, n_draws=R, coverage=cov,
                             coverage_lo=clo, coverage_hi=chi, coverage_mcse=np.sqrt(cov * (1 - cov) / R),
                             cov_ok=bool(clo <= NOMINAL <= chi), under_covers=bool(chi < NOMINAL),
                             mean_width=w[(m, c)].mean(), width_ratio_vs_ppipp=ratio, width_ratio_lo=rlo, width_ratio_hi=rhi,
                             ref_interval=ref_c, width_matched95=2 * cq * se.mean() if c == "wald" else np.nan,
                             bias=np.mean(est - th), est_sd=est.std(ddof=1), mean_se=se.mean()))
        if nominal_sweep and "wald" in cons:
            t = tstat(est, se, th)
            for nom in (0.5, 0.7, 0.8, 0.9, 0.95, 0.99):
                q = stats.norm.ppf(1 - (1 - nom) / 2)
                mrows.append(dict(**meta, method=m, n=n, N=N, nominal=nom, n_draws=R, coverage=(t <= q).mean(),
                                  width=2 * q * se.mean()))
    return rows, mrows, w
