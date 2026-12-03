"""Statistics for the capacity-threshold predictions P1-P4 on a result frame with a common (arch,p,op,lr,wd,...) setting."""
import os
import numpy as np, pandas as pd
from scipy import stats
from common import *

NAMES = ["w_mem", "w_delay", "w_strong", "w_vfit"]

def rates(df, col, widths):
    return np.array([df[df.width == w][col].mean() if (df.width == w).any() else np.nan for w in widths])

def thresholds(lab, rl, fracs, widths, level=0.5):
    """per-fraction thresholds: w_mem (RL fit-rate crosses level), w_delay / w_strong (labelled delayed / strong rate crosses level)."""
    out = {}
    for f in fracs:
        l = lab[np.isclose(lab.frac, f)]; r = rl[np.isclose(rl.frac, f)]
        wm = cross_width(widths, rates(r, "fit_ok", widths), level) if len(r) else np.nan
        wd = cross_width(widths, rates(l, "delayed", widths), level)
        ws = cross_width(widths, rates(l, "strong", widths), level)
        wv = cross_width(widths, rates(l, "memfit", widths), level)   # post hoc (amendment A1): uncensored V_fit<0.5 measure
        out[f] = (wm, wd, ws, wv)
    return out

def prep(df):
    df = df.copy(); df["fit_ok"] = df.t_fit.notna().astype(float)
    df["memfit"] = (df.t_fit.notna() & (df.va_at_fit < 0.5)).astype(float)
    df["delayed"] = df["delayed"].astype(float); df["strong"] = df["strong"].astype(float)
    return df

def slope(ns, ws):
    ws = np.asarray(ws, float); ok = np.isfinite(ws) & (ws > 0)
    if ok.sum() < 3: return np.nan
    return stats.linregress(np.log(np.asarray(ns)[ok]), np.log(np.asarray(ws)[ok])).slope

def threshold_table(lab, rl, fracs, widths, p, B=int(os.environ.get("GROK_B", 2000)), seed=0):
    lab, rl = prep(lab), prep(rl)
    ns = [f * p * p for f in fracs]
    pt = thresholds(lab, rl, fracs, widths)
    rng = np.random.RandomState(seed)
    reps_l, reps_r = np.sort(lab.rep.unique()), np.sort(rl.rep.unique())
    gl = {r: lab[lab.rep == r] for r in reps_l}; gr = {r: rl[rl.rep == r] for r in reps_r}
    boots = []
    for _ in range(B):
        L = pd.concat([gl[r].assign(rep=i) for i, r in enumerate(rng.choice(reps_l, len(reps_l)))])
        R = pd.concat([gr[r].assign(rep=i) for i, r in enumerate(rng.choice(reps_r, len(reps_r)))])
        boots.append(thresholds(L, R, fracs, widths))
    rows = []
    for j, f in enumerate(fracs):
        row = dict(frac=f, n=int(round(f * p * p)))
        for k, nm in enumerate(NAMES):
            b = np.array([bt[f][k] for bt in boots], float)
            lo, hi = ci(b)
            row[nm] = pt[f][k]; row[nm + "_lo"] = lo; row[nm + "_hi"] = hi; row[nm + "_nboot_nan"] = int(np.isnan(b).sum())
        rows.append(row)
    tab = pd.DataFrame(rows)
    sl = {}
    for k, nm in enumerate(NAMES):
        s0 = slope(ns, [pt[f][k] for f in fracs])
        bs = np.array([slope(ns, [bt[f][k] for f in fracs]) for bt in boots], float)
        sl[nm] = (s0,) + ci(bs)
    # difference of slopes (delay minus mem) bootstrap
    d = np.array([slope(ns, [bt[f][1] for f in fracs]) - slope(ns, [bt[f][0] for f in fracs]) for bt in boots], float)
    sl["delay_minus_mem"] = (sl["w_delay"][0] - sl["w_mem"][0],) + ci(d)
    d2 = np.array([slope(ns, [bt[f][3] for f in fracs]) - slope(ns, [bt[f][0] for f in fracs]) for bt in boots], float)
    sl["vfit_minus_mem"] = (sl["w_vfit"][0] - sl["w_mem"][0],) + ci(d2)
    # ratio w_delay / w_mem per f
    return tab, sl

def p1_below_threshold(lab, tab, frac_below=0.5):
    """share of labelled runs that are 'delayed' at widths <= frac_below * w_mem(f), pooled over f; Wilson CI."""
    k = n = 0; per = []
    for _, r in tab.iterrows():
        if not np.isfinite(r.w_mem): continue
        sub = lab[np.isclose(lab.frac, r.frac) & (lab.width <= frac_below * r.w_mem)]
        k += int(sub.delayed.sum()); n += len(sub); per.append((r.frac, int(sub.delayed.sum()), len(sub)))
    return k, n, wilson(k, n), per

def spearman_boot(lab, tab, B=int(os.environ.get("GROK_B", 2000)), seed=0, col="G_all"):
    """Spearman rho between log2 width and G (censored runs ranked by their lower bound), over runs that fit and have w >= w_mem(f); stratified by f then pooled (mean of per-f rho)."""
    def rho(d):
        rs = []
        for _, r in tab.iterrows():
            if not np.isfinite(r.w_mem): continue
            s = d[np.isclose(d.frac, r.frac) & (d.width >= r.w_mem) & d.t_fit.notna()]
            if s.width.nunique() >= 3:
                rs.append(stats.spearmanr(np.log2(s.width), s[col])[0])
        return np.nanmean(rs) if rs else np.nan
    r0 = rho(lab)
    b = boot_reps(lab, rho, B=B, seed=seed)
    return r0, ci(b)

def loglog_slopes(lab, tab, B=int(os.environ.get("GROK_B", 2000)), seed=0):
    """OLS slope of log t on log w, using runs with w >= w_mem(f), per quantity, fraction-fixed effects (demeaned within f)."""
    def sl(d, col):
        xs, ys = [], []
        for _, r in tab.iterrows():
            if not np.isfinite(r.w_mem): continue
            s = d[np.isclose(d.frac, r.frac) & (d.width >= r.w_mem) & d[col].notna() & d.t_fit.notna()]
            if len(s) < 3: continue
            x = np.log(s.width.values); y = np.log(s[col].values)
            xs.append(x - x.mean()); ys.append(y - y.mean())
        if not xs: return np.nan
        x = np.concatenate(xs); y = np.concatenate(ys)
        return (x * y).sum() / (x * x).sum()
    res = {}
    for col in ["t_fit", "t_gen"]:
        res[col] = (sl(lab, col),) + ci(boot_reps(lab, lambda d: sl(d, col), B=B, seed=seed))
    dd = lambda d: sl(d, "t_gen") - sl(d, "t_fit")
    res["gen_minus_fit"] = (dd(lab),) + ci(boot_reps(lab, dd, B=B, seed=seed))
    return res
