"""E8 coverage-matched width of the quantile intervals (`isotonic_xfit` and the baseline `ppipp`), the quantile counterpart of the matched-coverage tool of E3/E8-OLS.

Usage: e8_matched_quantile.py DATASET OUTDIR WORKERS [R [n:N]]
The interval of E8 is {theta: |H(theta) - tau| <= z se(theta)} (grid of labeled-sample quantiles, `e8_ols_quantile.inv_ci`).  For every z of a grid (1.0 to 3.2) the interval is
built on every draw and the coverage of the pool quantile q is the share of draws with lo <= q <= hi (the DELIVERED interval, hull of the accepted grid points; this is not the same
as P(|t*| <= z) with t* = (H(q) - tau) / se(q), because the hull and the grid discretisation can include q when t* rejects it).  `z95` is the smallest z whose interval coverage reaches 0.95
(coverage made non-decreasing in z, linear interpolation), `width_matched95` the mean width of the same interval at that z.  Both methods are matched to interval coverage 0.95, so a baseline that
over-covers is not credited with its extra width, nor the recalibrated interval charged for under-covering.  The t*-based z (`z95_t`, `width_matched95_t`) is kept as a diagnostic: it matches
the coverage of the point test, not of the delivered interval.
Same draws as the E8 runs (identical seed streams: key, chunk), R (default 4000) draws of each cell, the delivered draws, so the nominal-level coverage here equals the delivered E8 coverage (a check);
widths are computed on a z grid (1.0 to 3.2) and the matched width interpolates the mean width at z95; the CI of the matched ratio is a bootstrap over draws that redoes the z95 and the
interpolation (B = 500).  `cannot_match` = z95 outside the grid or no finite t*.  Cells: the non-atom quantile rows of E8 (atom rows and finite_pop_demo cells are not ranked and are skipped).
Writes OUTDIR/e8m_<dataset>[_n<n>_N<N>].csv.
"""
import os, sys, zlib, time
import numpy as np, pandas as pd
import multiprocessing as mp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e8_ols_quantile as e
from pwci.data import load, draw

METHODS = ("ppipp", "isotonic_xfit")
TAUS_OF = {"gene_expression": (0.25, 0.5, 0.75), "census_income": (0.5, 0.75)}      # non-atom rows (E1b/E8 `atom_flag`)
ZGRID = np.round(np.arange(1.0, 3.2001, 0.02), 4)
_C = {}


def fpc_demo(M, n, N):
    return (n + N) / M > 0.05                      # finite-population rule of the study: not ranked


def draw_paths(rng, n, N, taus, qs):
    Y, f, M = _C["Y"], _C["f"], _C["M"]
    il, iu = draw(rng, M, n, N)
    yl, fl, fu = Y[il], f[il], f[iu]
    seed = int(rng.integers(2 ** 32))
    out = {}
    for tau in e.TAUS:                                        # same rng consumption as e8_ols_quantile.q_draw (only the draw and one seed are consumed from rng)
        if tau not in taus:
            continue
        s = np.sqrt(tau * (1 - tau) / n)
        t_ = np.union1d(np.linspace(-e.SPAN, e.SPAN, e.G), np.linspace(-e.WIDE, e.WIDE, 21))
        theta = np.unique(np.quantile(yl, np.clip(tau + s * t_, 1 / (2 * n), 1 - 1 / (2 * n))))
        H, S = e.quantile_methods(yl, fl, fu, theta, seed)
        H0, S0 = e.quantile_methods(yl, fl, fu, np.array([qs[tau]]), seed)     # statistics at the truth
        for m in METHODS:
            with np.errstate(divide="ignore", invalid="ignore"):
                tstar = (H0[m][0] - tau) / S0[m][0] if S0[m][0] > 0 else (np.inf if H0[m][0] != tau else 0.0)
            wz = np.empty(len(ZGRID))
            hz = np.empty(len(ZGRID), dtype=bool)
            for k, z in enumerate(ZGRID):
                e.Z = z
                lo, hi, _ = e.inv_ci(theta, H[m], S[m], tau)
                wz[k] = hi - lo
                hz[k] = lo <= qs[tau] <= hi
            e.Z = 1.959963984540054
            lo, hi, _ = e.inv_ci(theta, H[m], S[m], tau)
            out[(tau, m)] = (abs(tstar), wz, lo, hi, hz)
    return out


def _chunk(args):
    n, N, base, key, ch, R, taus, qs = args
    rng = np.random.default_rng(np.random.SeedSequence([base, key, ch]))
    return [draw_paths(rng, n, N, taus, qs) for _ in range(R)]


def z_cov(hz, target=0.95):
    """Smallest z of ZGRID whose interval coverage reaches `target` (coverage made non-decreasing, interpolated); nan if not reached."""
    cov = np.maximum.accumulate(hz.mean(0))
    if cov[-1] < target or cov[0] >= target:
        return np.nan
    k = int(np.argmax(cov >= target))
    c0, c1 = cov[k - 1], cov[k]
    return ZGRID[k - 1] + (target - c0) / (c1 - c0) * (ZGRID[k] - ZGRID[k - 1])


def matched(t, wz, hz, rng, B=500):
    """Point estimate and bootstrap draws of (z95 by interval coverage, matched mean width, z95_t by |t*|, width at z95_t)."""
    def one(tt, ww, hh):
        z95 = z_cov(hh)
        zt = np.quantile(tt, 0.95)
        wbar = ww.mean(0)
        w = np.interp(z95, ZGRID, wbar) if np.isfinite(z95) else np.nan
        wt = np.interp(zt, ZGRID, wbar) if np.isfinite(zt) and ZGRID[0] <= zt <= ZGRID[-1] else np.nan
        return z95, w, zt, wt
    pt = one(t, wz, hz)
    R = len(t)
    bs = [one(t[i], wz[i], hz[i]) for i in (rng.integers(0, R, R) for _ in range(B))]
    return pt, bs


def main(name, outdir, workers, R, only=None):
    Y, f, X = load(name)
    _C.update(Y=Y, f=f, M=len(Y))
    taus = TAUS_OF[name]
    qs = {t: np.quantile(Y, t) for t in e.TAUS}
    os.makedirs(outdir, exist_ok=True)
    tag = "" if only is None else "_n%d_N%d" % next(iter(only))
    rows = []
    for n, N in e.cells(len(Y), only):
        if fpc_demo(len(Y), n, N):
            continue
        t0 = time.time()
        key = zlib.crc32(f"{name}|quantile|{n}|{N}".encode())
        nch = int(np.ceil(R / e.CHUNK))
        args = [(n, N, e.SEED_BASE, key, i, min(e.CHUNK, R - i * e.CHUNK), taus, qs) for i in range(nch)]
        with mp.get_context("fork").Pool(workers) as p:
            res = p.map(_chunk, args)
        draws = [d for r in res for d in r]
        for tau in taus:
            T, W, HZ, cov, wnom = {}, {}, {}, {}, {}
            for m in METHODS:
                T[m] = np.array([d[(tau, m)][0] for d in draws])
                W[m] = np.array([d[(tau, m)][1] for d in draws])
                HZ[m] = np.array([d[(tau, m)][4] for d in draws])
                lo = np.array([d[(tau, m)][2] for d in draws])
                hi = np.array([d[(tau, m)][3] for d in draws])
                cov[m] = ((lo <= qs[tau]) & (qs[tau] <= hi)).mean()
                wnom[m] = (hi - lo).mean()
            rng = np.random.default_rng(int(tau * 100) + n)
            (zi, wi, zti, wti), bi = matched(T["isotonic_xfit"], W["isotonic_xfit"], HZ["isotonic_xfit"], rng)
            rng = np.random.default_rng(int(tau * 100) + n)           # same resamples for both methods: paired
            (zp, wp, ztp, wtp), bp = matched(T["ppipp"], W["ppipp"], HZ["ppipp"], rng)
            ratio = wi / wp if np.isfinite(wi) and np.isfinite(wp) else np.nan
            br = np.array([a[1] / b[1] for a, b in zip(bi, bp)])
            br = br[np.isfinite(br)]
            lo_r, hi_r = (np.quantile(br, 0.025), np.quantile(br, 0.975)) if len(br) > 50 else (np.nan, np.nan)
            for m, z95, wm, zt_, wt_ in (("isotonic_xfit", zi, wi, zti, wti), ("ppipp", zp, wp, ztp, wtp)):
                rows.append(dict(dataset=name, estimand=f"quantile_{tau}", n=n, N=N, N_over_n=N // n, method=m, n_draws_matched=R,
                                 coverage_196_interval=cov[m], coverage_196_t=(T[m] <= 1.959963984540054).mean(), z95=z95, z95_t=zt_, width_matched95_t=wt_,
                                 coverage_at_z95=(np.nan if not np.isfinite(z95) else np.interp(z95, ZGRID, HZ[m].mean(0))),
                                 mean_width_196=wnom[m], width_matched95=wm, cannot_match=bool(not np.isfinite(wm)),
                                 matched_ratio_vs_ppipp=1.0 if m == "ppipp" else ratio,
                                 matched_ratio_lo=1.0 if m == "ppipp" else lo_r, matched_ratio_hi=1.0 if m == "ppipp" else hi_r,
                                 boot_B=500, truth=qs[tau], seed_base=e.SEED_BASE))
        print(f"{name} matched n={n} N={N} R={R} {time.time() - t0:.0f}s", flush=True)
        pd.DataFrame(rows).to_csv(os.path.join(outdir, f"e8m_{name}{tag}.partial.csv"), index=False)
    pd.DataFrame(rows).to_csv(os.path.join(outdir, f"e8m_{name}{tag}.csv"), index=False)
    os.remove(os.path.join(outdir, f"e8m_{name}{tag}.partial.csv"))


if __name__ == "__main__":
    only = None
    if len(sys.argv) > 5:
        a, b = sys.argv[5].split(":")
        only = {(int(a), int(b))}
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 4000, only)
