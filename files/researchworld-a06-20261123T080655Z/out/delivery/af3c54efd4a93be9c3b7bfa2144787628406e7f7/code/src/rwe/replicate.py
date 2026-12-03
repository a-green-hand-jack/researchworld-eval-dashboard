"""Search-then-report replications against known fresh accuracy.

`one_rep` runs one optimiser on one search set and applies every reporter to its outcome log, for two targets:
  level  : theta(c*)            (fresh accuracy of the selected config)
  delta  : theta(c*) - theta(c0) (fresh improvement over the pre-specified default c0, column 0 of the menu)
"""
import numpy as np
from scipy import stats
from . import reporters as R
from functools import partial
from .optim import random_search, successive_halving, greedy_local

OPT = {"random": random_search, "sh": successive_halving, "greedy": greedy_local}
LEVEL_REPORTERS = ("R0", "R0b", "R0c", "R1", "R2", "R3a", "R3b", "R3bml", "R3c", "R3ch", "R3d")
DELTA_REPORTERS = ("R0", "R0c", "R1", "R3a", "R3b", "R3c")


def normal_ci(x):
    n = len(x)
    m = x.mean()
    se = x.std(ddof=1) / np.sqrt(n) if n > 1 else 0.0
    return m, m - R.Z975 * se, m + R.Z975 * se


def sample_cfgs(M, K, rng):
    """c0 (id 0) is always evaluated; the other K-1 configs are drawn from the rest of the menu."""
    return np.concatenate([[0], rng.choice(np.arange(1, M), K - 1, replace=False)]).astype(int)


def one_rep(world, Yd, cfgs, opt, rng, reporters=LEVEL_REPORTERS, delta_reporters=DELTA_REPORTERS, m_frac=0.3, folds=5,
            Yt=None, shortlist=5):
    n, M = Yd.shape
    K = len(cfgs)
    search = OPT[opt]
    if opt == "greedy":
        search = partial(search, attrs=world.attrs)
    Yobs, sel, vis = search(Yd, cfgs, rng)
    cid = int(vis[sel])
    th = world.theta
    out = dict(n=n, K=K, opt=opt, cfg=cid, theta=th[cid], theta_se=world.theta_se[cid],
               S=float(np.nanmean(Yobs[:, sel])), S_c0=float(Yd[:, 0].mean()), theta_c0=th[0],
               theta_best=float(th[vis].max()), theta_mean=float(th[vis].mean()))
    # paired test of "selected config better than c0" on the search questions (what a paper would run on reported scores)
    if cid != 0:
        d = Yd[:, cid] - Yd[:, 0]
        sd = d.std(ddof=1)
        t = d.mean() / (sd / np.sqrt(n)) if sd > 0 else 0.0
        out["p_vs_c0"] = float(stats.norm.sf(t))   # one-sided: improvement
    else:
        out["p_vs_c0"] = 1.0
    complete = not np.isnan(Yobs).any()
    est = {}
    if "R0" in reporters:
        est["R0"] = R.r0_naive(Yobs, sel)
    if "R0c" in reporters and Yt is not None:
        # R0c: the winner is picked among the top-`shortlist` configs of the search by their score on a separate test set
        # that is then also used to report it (a test set reused for choosing).
        sc = np.nanmean(Yobs, axis=0)
        top = np.argsort(-sc + 1e-9 * rng.random(len(sc)))[:shortlist]
        tcol = np.array([Yt[:, vis[j]].mean() for j in top])
        jc = int(top[_amax(tcol, rng)])
        cc = int(vis[jc])
        y = Yt[:, cc]
        lo, hi = R.wilson(y.sum(), len(y))
        est["R0c"] = (y.mean(), lo, hi)
        out["theta_R0ccfg"] = th[cc]
        out["delta_R0ccfg"] = th[cc] - th[0]
    if "R0b" in reporters:
        # R0b: the optimiser's internal validation split (30% of D) both selects among the candidates and is the score printed
        m = int(round(m_frac * n))
        vidx = rng.permutation(n)[:m]
        Yv, selv, visv = search(Yd[vidx], cfgs, rng)
        cb = int(visv[selv])
        y = Yd[vidx, cb]
        lo, hi = R.wilson(y.sum(), m)
        est["R0b"] = (y.mean(), lo, hi)
        out["theta_R0bcfg"] = th[cb]
    if "R1" in reporters:
        m = int(round(m_frac * n))
        perm = rng.permutation(n)
        rep_idx, s_idx = perm[:m], perm[m:]
        _, sel2, vis2 = search(Yd[s_idx], cfgs, rng)
        c2 = int(vis2[sel2])
        y = Yd[rep_idx, c2]
        lo, hi = R.wilson(y.sum(), m)
        est["R1"] = (y.mean(), lo, hi)
        out["theta_R1cfg"] = th[c2]          # R1 reports the config chosen on the search part only
    if "R2" in reporters:
        perm = rng.permutation(n)
        parts = np.array_split(perm, folds)
        hits, thetas = [], []
        for f in range(folds):
            tr = np.concatenate([parts[g] for g in range(folds) if g != f])
            _, s2, v2 = search(Yd[tr], cfgs, rng)
            hits.append(Yd[parts[f], v2[s2]])
            thetas.append(th[v2[s2]])
        h = np.concatenate(hits)
        lo, hi = R.wilson(h.sum(), len(h))
        est["R2"] = (h.mean(), lo, hi)
        out["theta_R2fold"] = float(np.mean(thetas))
    if complete and K > 1:
        Yc = Yobs
        if "R3a" in reporters: est["R3a"] = R.r3a_oob(Yc, sel, rng)
        if "R3b" in reporters: est["R3b"] = R.eb_shrink(Yc, sel)
        if "R3bml" in reporters: est["R3bml"] = R.eb_shrink(Yc, sel, tau="ml")
        if "R3c" in reporters: est["R3c"] = R.r3c_conditional(Yc, sel)
        if "R3ch" in reporters: est["R3ch"] = R.r3c_conditional(Yc, sel, hybrid_beta=0.01, rng=rng, B=500)
        if "R3d" in reporters: est["R3d"] = R.r3d_simultaneous(Yc, sel, rng, B=500)
    elif complete:
        for k in ("R3a", "R3b", "R3bml", "R3c", "R3ch", "R3d"):
            est[k] = est["R0"]
    for k, (e, lo, hi) in est.items():
        out[k + "_est"], out[k + "_lo"], out[k + "_hi"] = float(e), float(lo), float(hi)

    # ---- improvement over c0 ----
    if delta_reporters:
        dth = th[cid] - th[0]
        out["delta"] = dth
        Ydiff = Yobs - Yobs[:, [0]]             # column 0 of the log is c0 (all-zero after differencing)
        dest = {}
        if cid != 0:
            dest["R0"] = normal_ci(Ydiff[:, sel])
        else:
            dest["R0"] = (0.0, 0.0, 0.0)
        if "R0c" in delta_reporters and Yt is not None and "R0c" in est:
            dd = Yt[:, cc] - Yt[:, 0]
            dest["R0c"] = normal_ci(dd) if cc != 0 else (0.0, 0.0, 0.0)
        if "R1" in delta_reporters:
            m = int(round(m_frac * n))
            perm = rng.permutation(n)
            rep_idx, s_idx = perm[:m], perm[m:]
            _, sel2, vis2 = search(Yd[s_idx], cfgs, rng)
            c2 = int(vis2[sel2])
            dd = Yd[rep_idx, c2] - Yd[rep_idx, 0]
            dest["R1"] = normal_ci(dd) if c2 != 0 else (0.0, 0.0, 0.0)
            out["delta_R1cfg"] = th[c2] - th[0]
        if complete and K > 1:
            if "R3a" in delta_reporters: dest["R3a"] = R.r3a_oob(Ydiff, sel, rng, binary=False)
            if "R3b" in delta_reporters: dest["R3b"] = R.eb_shrink(Ydiff, sel)
            if "R3c" in delta_reporters: dest["R3c"] = R.r3c_conditional(Ydiff, sel)
        for k, (e, lo, hi) in dest.items():
            out["D" + k + "_est"], out["D" + k + "_lo"], out["D" + k + "_hi"] = float(e), float(lo), float(hi)
    out["_Yobs"] = None
    out["_winner_col"] = Yd[:, cid]
    return out


def _amax(x, rng):
    ties = np.flatnonzero(x >= x.max() - 1e-12)
    return int(ties[rng.integers(len(ties))])


def paired_p(ya, yb):
    """Two-sided paired normal-approximation test of equal accuracy on the same questions; returns (diff, p)."""
    d = ya - yb
    sd = d.std(ddof=1)
    if sd == 0:
        return 0.0, 1.0
    t = d.mean() / (sd / np.sqrt(len(d)))
    return float(d.mean()), float(2 * stats.norm.sf(abs(t)))
