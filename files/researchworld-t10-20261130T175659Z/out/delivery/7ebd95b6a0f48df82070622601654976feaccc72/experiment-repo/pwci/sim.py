"""Repeated-draw simulation engine: per-draw point estimates, standard errors and intervals for named methods.

A *method* is (name, fn, constructions): fn(y, f_lab, f_unl, rng) -> (y, c, u); constructions subset of
{'wald','wald_clip','t','boot' (studentised bootstrap, clipped to [0,1]),'wilson','wilson_raw'}. Results per cell are per-draw arrays (R,) keyed '<method>|est', '|se', '|<constr>_lo/hi'.
Seeds: SeedSequence([base_seed, cell_key, chunk]) so results do not depend on the number of workers.
"""
import numpy as np
import multiprocessing as mp
from scipy import stats
from . import estimators as E, intervals as I

ALPHA = 0.05


def _one_draw(sampler, methods, rng, n, N, extras=None):
    fl, y, fu, theta = sampler(rng, n, N)
    out = {"theta": theta}
    if extras is not None:
        out.update(extras(y, fl, fu, rng))
    for name, fn, cons in methods:
        yy, c, u = fn(y, fl, fu, rng)
        th, se = E.point_and_se(yy, c, u)
        out[f"{name}|est"] = th
        out[f"{name}|se"] = se
        for k in cons:
            if k == "wald":
                lo, hi = I.wald(yy, c, u, ALPHA)
            elif k == "t":
                lo, hi = I.wald(yy, c, u, ALPHA, t=True)
            elif k == "wald_clip":    # Wald clipped to [0,1] (bounded Y; the fair comparator of the clipped constructions)
                lo, hi = I.wald(yy, c, u, ALPHA)
                lo, hi = max(lo, 0.0), min(hi, 1.0)
            elif k == "boot":
                lo, hi = I.boot_t(yy, c, u, ALPHA, B=300, rng=rng)
                lo, hi = max(lo, 0.0), min(hi, 1.0)   # unclipped it is unbounded whenever a resample has zero variance (sparse binary Y)
            elif k == "wilson":       # clipped to [0,1]
                lo, hi = I.wilson(yy, c, u, ALPHA, clip=True)
            elif k == "wilson_raw":
                lo, hi = I.wilson(yy, c, u, ALPHA, clip=False)
            else:
                raise ValueError(k)
            out[f"{name}|{k}_lo"], out[f"{name}|{k}_hi"] = lo, hi
    return out


_G = {}


def _init(sampler, methods, n, N, extras=None):
    _G.update(sampler=sampler, methods=methods, n=n, N=N, extras=extras)


def _chunk(args):
    base, cell_key, chunk, R = args
    rng = np.random.default_rng(np.random.SeedSequence([base, cell_key, chunk]))
    rows = [_one_draw(_G["sampler"], _G["methods"], rng, _G["n"], _G["N"], _G["extras"]) for _ in range(R)]
    keys = rows[0].keys()
    return {k: np.array([r[k] for r in rows]) for k in keys}


def run_cell(sampler, methods, n, N, R, base_seed, cell_key, workers=1, chunk_size=100, extras=None):
    nch = int(np.ceil(R / chunk_size))
    sizes = [min(chunk_size, R - i * chunk_size) for i in range(nch)]
    args = [(base_seed, cell_key, i, s) for i, s in enumerate(sizes)]
    if workers > 1:
        with mp.get_context("fork").Pool(workers, initializer=_init, initargs=(sampler, methods, n, N, extras)) as p:
            res = p.map(_chunk, args)
    else:
        _init(sampler, methods, n, N, extras)
        res = [_chunk(a) for a in args]
    return {k: np.concatenate([r[k] for r in res]) for k in res[0]}


def summarize(res, method, cons="wald"):
    """Coverage (with Wilson MC CI), mean width, median width for one method/construction."""
    th = res["theta"]
    if cons in ("wald", "t") and f"{method}|{cons}_lo" not in res:
        se = res[f"{method}|se"]
        q = stats.norm.ppf(1 - ALPHA / 2)
        lo, hi = res[f"{method}|est"] - q * se, res[f"{method}|est"] + q * se
    else:
        lo, hi = res[f"{method}|{cons}_lo"], res[f"{method}|{cons}_hi"]
    cov = ((lo <= th) & (th <= hi)).astype(float)
    R = len(cov)
    p = cov.mean()
    z = 1.96
    c_lo = (p + z * z / (2 * R) - z * np.sqrt(p * (1 - p) / R + z * z / (4 * R * R))) / (1 + z * z / R)
    c_hi = (p + z * z / (2 * R) + z * np.sqrt(p * (1 - p) / R + z * z / (4 * R * R))) / (1 + z * z / R)
    w = hi - lo
    return dict(coverage=p, cov_lo=c_lo, cov_hi=c_hi, width=w.mean(), width_med=np.median(w),
                est_sd=res[f"{method}|est"].std(), mean_se=res[f"{method}|se"].mean())


def width_at_matched_coverage(res, method, target=0.95):
    """Width of the symmetric interval est +- c*se with c the empirical `target` quantile of |est-theta|/se."""
    t = np.abs(res[f"{method}|est"] - res["theta"]) / res[f"{method}|se"]
    c = np.quantile(t, target)
    return 2 * c * res[f"{method}|se"].mean(), c


def paired_ratio_ci(w_a, w_b, B=2000, seed=0):
    """Ratio of mean widths (a over b), bootstrap CI over draws (paired)."""
    rng = np.random.default_rng(seed)
    R = len(w_a)
    idx = rng.integers(0, R, size=(B, R))
    r = w_a[idx].mean(1) / w_b[idx].mean(1)
    return w_a.mean() / w_b.mean(), np.quantile(r, 0.025), np.quantile(r, 0.975)
