"""Summaries of cell files: coverage (MC CI), mean width (CI), paired width ratios, matched-coverage widths."""
import json, glob
import numpy as np
import pandas as pd
from scipy import stats

Z95 = 1.959964


def load(path):
    d = np.load(path, allow_pickle=False)
    meta = json.loads(str(d["meta"]))
    return {k: d[k] for k in d.files if k != "meta"}, meta


def wilson(k, n, z=1.96):
    p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def boot_ratio(wa, wb, rng, B=1000):
    """ratio of mean widths a/b over paired reps, bootstrap CI"""
    r = len(wa); i = rng.integers(0, r, (B, r))
    rat = wa[i].mean(1) / wb[i].mean(1)
    return wa.mean() / wb.mean(), np.quantile(rat, .025), np.quantile(rat, .975)


def matched_width(cover_by_c, width_by_c, cgrid, target=0.95):
    """width at the critical value c* where (monotone-smoothed) coverage reaches target, linear interpolation in c;
    NaN if target is outside the evaluated range."""
    cov = np.maximum.accumulate(cover_by_c)
    if cov[-1] < target:
        return np.nan, np.nan
    if cov[0] >= target:
        return np.nan, np.nan
    j = np.searchsorted(cov, target)
    w = (target - cov[j - 1]) / max(cov[j] - cov[j - 1], 1e-12)
    cstar = cgrid[j - 1] + w * (cgrid[j] - cgrid[j - 1])
    return cstar, width_by_c[j - 1] + w * (width_by_c[j] - width_by_c[j - 1])


def summarize_mean(out, meta, ref="ppipp", seed=0):
    rng = np.random.default_rng(seed)
    arms = meta["arms"]; t = meta["truth_mean"]; est, se = out["mean_est"], out["mean_se"]
    R = est.shape[0]; rows = []
    iref = arms.index(ref)
    for a, name in enumerate(arms):
        if not np.isfinite(est[:, a]).all():
            continue
        err = np.abs(est[:, a] - t)
        cov = (err <= Z95 * se[:, a])
        covt = (err <= stats.t.ppf(.975, meta["n"] - 1) * se[:, a])
        w = 2 * Z95 * se[:, a]
        cstar = np.quantile(err / se[:, a], 0.95)
        lo, hi = wilson(cov.sum(), R)
        rr = boot_ratio(w, 2 * Z95 * se[:, iref], rng)
        rows.append(dict(estimand="mean", arm=name, cover=cov.mean(), cover_lo=lo, cover_hi=hi, cover_t=covt.mean(),
                         width=w.mean(), width_se=w.std(ddof=1) / np.sqrt(R), ratio_vs_ref=rr[0], ratio_lo=rr[1], ratio_hi=rr[2],
                         cstar=cstar, width_matched=2 * cstar * se[:, a].mean(), reps=R))
    for ip, name in enumerate(["pkg_ppi", "pkg_ppipp"]):  # ppi-python 0.2.3 as published (alpha=0.05, lam clipped to [0,1])
        lo_, hi_ = out["pkg_mean"][:, ip, 0], out["pkg_mean"][:, ip, 1]
        cov = (lo_ <= t) & (t <= hi_); w = hi_ - lo_
        l, h = wilson(cov.sum(), R)
        rr = boot_ratio(w, 2 * Z95 * se[:, iref], rng)
        rows.append(dict(estimand="mean", arm=name, cover=cov.mean(), cover_lo=l, cover_hi=h, cover_t=np.nan, width=w.mean(),
                         width_se=w.std(ddof=1) / np.sqrt(R), ratio_vs_ref=rr[0], ratio_lo=rr[1], ratio_hi=rr[2], reps=R))
    df = pd.DataFrame(rows)
    for k in ("source", "n", "N", "pool", "frac"):
        df[k] = meta[k]
    return df


def summarize_quant(out, meta, ref="ppipp", seed=0):
    rng = np.random.default_rng(seed)
    arms, qs, cg = meta["arms"], meta["qs"], np.array(meta["cgrid"])
    tq = np.array(meta["truth_q"]); lo, hi = out["q_lo"].astype(float), out["q_hi"].astype(float)
    R = lo.shape[0]; iref = arms.index(ref); i95 = int(np.where(np.isclose(cg, 1.96))[0][0]); rows = []
    for iq, q in enumerate(qs):
        if not meta["q_valid"][iq]:
            continue
        covc = ((lo[:, :, iq] <= tq[iq]) & (tq[iq] <= hi[:, :, iq]))  # reps, arms, c
        widc = hi[:, :, iq] - lo[:, :, iq]
        for a, name in enumerate(arms):
            cov = covc[:, a, i95]; w = widc[:, a, i95]
            l, h = wilson(cov.sum(), R)
            rr = boot_ratio(w, widc[:, iref, i95], rng)
            cstar, wm = matched_width(covc[:, a].mean(0), widc[:, a].mean(0), cg)
            rows.append(dict(estimand=f"q{q:.2f}", q=q, arm=name, cover=cov.mean(), cover_lo=l, cover_hi=h, width=w.mean(),
                             width_se=w.std(ddof=1) / np.sqrt(R), ratio_vs_ref=rr[0], ratio_lo=rr[1], ratio_hi=rr[2],
                             cstar=cstar, width_matched=wm, clip=out["q_clip"][:, a, iq].mean(), reps=R))
    df = pd.DataFrame(rows)
    for k in ("source", "n", "N", "pool", "frac"):
        df[k] = meta[k]
    return df
