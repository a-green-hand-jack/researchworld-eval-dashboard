"""Real-data replicate for Track R (target = composition y observed, predictor output yhat given).
Used for CIFAR-10H (y = empirical annotator frequencies; yhat = softmax of a pretrained network, optionally a
soft-label refit head) and for any other (X, Y) composition set.  No oracle: efficiency is reported as raw
log-volume under Lebesgue (L), Aitchison (A, +inf if the region reaches the boundary) and truncated
Aitchison (Ad, min(y) >= delta) measures."""
import numpy as np
import pandas as pd
from . import geometry as G
from .scores import Context, ALL, family
from .conformal import conf_quantile, mondrian_quantiles
from .synth import method_thresholds, ALPHA


def featfn_real(X, yhat):
    return np.c_[G.ilr(yhat), G.entropy(yhat)]


def smoothed_cov(s_cal, s_te, covered_unused, rng, alpha=ALPHA):
    """coverage of the randomised (tie-broken) conformal region: include iff p > alpha,
    p = (#{cal > s} + U (#{cal = s} + 1)) / (n + 1)."""
    sc = np.sort(s_cal)
    n = len(sc)
    gt = n - np.searchsorted(sc, s_te, side="right")
    eq = np.searchsorted(sc, s_te, side="right") - np.searchsorted(sc, s_te, side="left")
    p = (gt + rng.uniform(size=len(s_te)) * (eq + 1)) / (n + 1)
    return p > alpha


def run_real_rep(X, Y, n_train, n_cal, seed, eps=1e-3, names=ALL, variant="raw", n_vx=100, do_vol=True,
                 strata_extra=None):
    """X: covariates for the predictor (variant 'raw': X = softmax itself; 'refit': X = log-softmax)."""
    rng = np.random.default_rng(seed)
    n = len(X)
    perm = rng.permutation(n)
    itr, ica, ite = perm[:n_train], perm[n_train:n_train + n_cal], perm[n_train + n_cal:]
    if variant == "raw":
        ctx = Context(Y.shape[1], eps=eps, seed=seed, featfn=featfn_real, vol_ext=True).fit(X[itr], Y[itr], frac_aux=1.0,
                                                                           yhat_fn=lambda Z: np.clip(Z, 1e-12, None) / np.clip(Z, 1e-12, None).sum(1, keepdims=True))
    else:
        ctx = Context(Y.shape[1], eps=eps, seed=seed, featfn=featfn_real, vol_ext=True).fit(X[itr], Y[itr], frac_aux=0.4)
    Xc, Yc, Xt, Yt = X[ica], Y[ica], X[ite], Y[ite]
    yh_c, yh_t = ctx.predict(Xc), ctx.predict(Xt)
    ctx._yh_cal = yh_c
    ent = G.entropy(yh_t)
    strata = {
        "minyhat": np.searchsorted(np.quantile(yh_t.min(1), [1 / 3, 2 / 3]), yh_t.min(1)),
        "entropy": np.searchsorted(np.quantile(ent, [1 / 3, 2 / 3]), ent),
        "class": yh_t.argmax(1),
    }
    if strata_extra is not None:
        strata.update({k: v[ite] for k, v in strata_extra.items()})
    rows = []
    sub = rng.choice(len(ite), size=min(n_vx, len(ite)), replace=False)
    for name in names:
        s_c = ctx.score(name, Xc, yh_c, Yc)
        q_t = method_thresholds(ctx, name, s_c, yh_t)
        s_t = ctx.score(name, Xt, yh_t, Yt)
        cov = s_t <= q_t
        row = dict(method=name, family=family(name), cov=cov.mean(), eps=eps, variant=variant, seed=seed)
        if not name.endswith("_m"):
            row["cov_rand"] = smoothed_cov(s_c, s_t, cov, rng).mean()
            row["frac_ties_cal"] = 1 - len(np.unique(s_c)) / len(s_c)
        for k, st in strata.items():
            cs = np.array([cov[st == j].mean() for j in np.unique(st) if (st == j).sum() >= 30])
            row[f"mincov_{k}"] = cs.min()
            row[f"gap_{k}"] = (1 - ALPHA) - cs.min()
        row["worst_gap"] = max(row[f"gap_{k}"] for k in ("minyhat", "entropy", "class"))
        if do_vol:
            lv = ctx.logvol(name, Xt[sub], yh_t[sub], q_t[sub], rng)
            row["logvolL"] = np.median(lv["L"])
            row["logvolAd"] = np.median(lv["Ad"])
            row["logvolA"] = np.median(lv["A"][np.isfinite(lv["A"])]) if np.isfinite(lv["A"]).any() else np.inf
            row["frac_infA"] = np.mean(~np.isfinite(lv["A"]))
            row["logvolL_q25"], row["logvolL_q75"] = np.quantile(lv["L"], [0.25, 0.75])
        rows.append(row)
    return pd.DataFrame(rows)
