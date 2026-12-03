"""E8: coverage and width for OLS coefficients and quantiles (the estimands where E1b found a large population ceiling).

Usage: e8_ols_quantile.py DATASET KIND OUTDIR WORKERS [R [n:N]]    KIND in {ols, quantile}
  ols      (census_income, census_education; X as shipped; information set f+X): truth = pool OLS coefficient; one row per coefficient.
  quantile (gene_expression, census_income, census_education; information set f): truth = pool tau-quantile, tau in {.25,.5,.75}.
Design (fixed here, before any E8 result): n in (100, 300, 1000), N/n in (1, 10), cells dropped when n+N exceeds the pool cap
(grid.pool_cap), R = 2000 draws per cell in the first runs, 4000 for the delivered quantile runs (same draws for all methods), seed base 20261209; 95% intervals.
Methods.  OLS:
  classical, ppi (lam=1), ppipp (lam=None, coord=None: ppi-python 0.2.3 default), ppipp_coord (lam tuned for the coefficient: the strongest shipped variant)
    -- all four are ppi_py.ppi.ppi_ols_ci itself;
  column (a), the calibrator sees f only and X enters through the score as in PPI++: linear_f_xfit (cross-fitted affine regression of Y on f: intercept and free slope) and
  isotonic_f_xfit (cross-fitted isotonic of Y on f); column (b), the calibrator also learns the X-dependence from the labels: linear_fx_xfit (cross-fitted OLS of Y on (1,f,X))
  and gbm_fx_xfit (cross-fitted boosted trees on (f,X); the calibrator of E1b).  The recalibrated ones are one-step estimators
  th0 + mean_lab(z - k g) + k mean_unl(g), th0 = labeled OLS, z = W (y - x'th0), g = W (m_hat - x'th0), W = Gamma^{-1} x (Gamma over all n+N rows), k = N/(n+N); Wald intervals
  from the empirical variances of the two terms.
 Quantile: CI = {theta: |H(theta) - tau| <= 1.96 se(theta)}, H = (calibrated) estimate of P(Y <= theta) on a grid of labeled-sample quantiles (levels tau + t sqrt(tau(1-tau)/n), t: 61 points in [-3.5,3.5] and 21 points in [-8,8]),
  crossing points by linear interpolation; methods: classical, ppi (lam=1, indicator of f<=theta; same construction as ppi-python's ppi_quantile_ci, checked in
  e8_check_quantile.py), ppipp (lam-hat(theta) as in ppi-python's PPI++ mean rule applied to the indicators: ppi-python ships no PPI++ quantile), isotonic_xfit (cross-fitted decreasing
  isotonic regression of 1{Y<=theta} on f, pooled form), linear_xfit (same with a cross-fitted affine regression of 1{Y<=theta} on f: separates the gain of using a smooth calibrated score instead of
  the threshold indicator 1{f<=theta} from the gain of the monotone shape; added after the first gene_expression run, which had R=2000 and no linear_xfit).  `grid_truncated`: fraction of draws whose accepted set touched the grid boundary.
Writes OUTDIR/e8_<dataset>_<kind>.csv (one row per cell x estimand x method).
"""
import os, sys, zlib, time
import numpy as np, pandas as pd
import multiprocessing as mp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pwci import estimators as E, summary, sim
from pwci.data import load, pool_cap, draw
from ppi_py import ppi as P

SEED_BASE, R_DEFAULT, CHUNK = 20261209, 2000, 50
N_GRID, RATIOS = (100, 300, 1000), (1, 10)
TAUS = (0.25, 0.5, 0.75)
Z = 1.959963984540054
G, SPAN, WIDE = 61, 3.5, 8.0
OLS_SETS, Q_SETS = ("census_income", "census_education"), ("gene_expression", "census_income", "census_education")
_C = {}


def cells(M, only=None):
    cap = pool_cap(M)
    cs = [(n, n * r) for n in N_GRID for r in RATIOS if n + n * r <= cap]
    cs += [c for c in (only or ()) if c not in cs and sum(c) <= cap]        # `only` may name a cell outside the grid (the n = 3000 OLS cells, Outline v15)
    return [c for c in cs if only is None or c in only]


# ----------------------------------------------------------------------------- OLS
def ols_recal(yl, fl, Xl, fu, Xu, rng, cal, use_x):
    n, N = len(yl), len(fu)
    k = N / (n + N)
    _, c, u = E.aipw(yl, fl, fu, cal, 5, rng, X_lab=Xl if use_x else None, X_unl=Xu if use_x else None, pooled=True)
    ml, mu = c / k, u / k
    th0 = np.linalg.lstsq(Xl, yl, rcond=None)[0]
    Gi = np.linalg.inv((Xl.T @ Xl + Xu.T @ Xu) / (n + N))
    Wl, Wu = Xl @ Gi, Xu @ Gi
    z = Wl * (yl - Xl @ th0)[:, None]
    gl = Wl * (ml - Xl @ th0)[:, None]
    gu = Wu * (mu - Xu @ th0)[:, None]
    est = th0 + (z - k * gl).mean(0) + k * gu.mean(0)
    se = np.sqrt((z - k * gl).var(0, ddof=1) / n + (k * gu).var(0, ddof=1) / N)
    return est, est - Z * se, est + Z * se


def ols_draw(rng, n, N):
    Y, f, X, M = _C["Y"], _C["f"], _C["X"], _C["M"]
    il, iu = draw(rng, M, n, N)
    yl, fl, Xl, fu, Xu = Y[il], f[il], X[il], f[iu], X[iu]
    d = X.shape[1]
    out = {}
    for nm, lam in (("classical", 0), ("ppi", 1), ("ppipp", None)):
        lo, hi = P.ppi_ols_ci(Xl, yl, fl, Xu, fu, alpha=0.05, lam=lam)
        out[nm] = ((lo + hi) / 2, lo, hi)
    lo, hi, ce = np.empty(d), np.empty(d), np.empty(d)
    for j in range(d):
        l, h = P.ppi_ols_ci(Xl, yl, fl, Xu, fu, alpha=0.05, lam=None, coord=j)
        lo[j], hi[j], ce[j] = l[j], h[j], (l[j] + h[j]) / 2
    out["ppipp_coord"] = (ce, lo, hi)
    for nm, cal, ux in (("linear_f_xfit", "linear", False), ("isotonic_f_xfit", "isotonic", False), ("linear_fx_xfit", "linear_fx", True), ("gbm_fx_xfit", "gbm", True)):
        out[nm] = ols_recal(yl, fl, Xl, fu, Xu, np.random.default_rng(rng.integers(2 ** 32)), cal, ux)
    return out


# ----------------------------------------------------------------------------- quantile
def inv_ci(theta, H, se, tau):
    """CI by inversion on the grid; returns lo, hi, truncated flag."""
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(se > 0, (H - tau) / se, np.where(H > tau, np.inf, np.where(H < tau, -np.inf, 0.0)))
    acc = np.where(np.abs(s) <= Z)[0]
    if len(acc) == 0:
        j = int(np.argmin(np.abs(s)))
        return theta[j], theta[j], False
    i0, i1 = acc[0], acc[-1]
    trunc = False
    if i0 == 0:
        lo, trunc = theta[0], True
    else:
        a, b = s[i0 - 1], s[i0]
        t = (-Z - a) / (b - a) if np.isfinite(a) and b != a else 1.0
        lo = theta[i0 - 1] + t * (theta[i0] - theta[i0 - 1])
    if i1 == len(theta) - 1:
        hi, trunc = theta[-1], True
    else:
        a, b = s[i1], s[i1 + 1]
        t = (Z - a) / (b - a) if np.isfinite(b) and b != a else 0.0
        hi = theta[i1] + t * (theta[i1 + 1] - theta[i1])
    return lo, hi, trunc


def quantile_methods(yl, fl, fu, theta, seed):
    n, N = len(yl), len(fu)
    H = {m: np.empty(len(theta)) for m in ("classical", "ppi", "ppipp", "isotonic_xfit", "linear_xfit")}
    S = {m: np.empty(len(theta)) for m in H}
    for g, t in enumerate(theta):
        yb, fb, fub = (yl <= t).astype(float), (fl <= t).astype(float), (fu <= t).astype(float)
        for m, args in (("classical", E.classical(yb, fb, fub)), ("ppi", E.ppi(yb, fb, fub, 1.0)),
                        ("ppipp", E.ppi(yb, fb, fub, E.ppi_lambda(yb, fb, fub))),
                        ("isotonic_xfit", E.aipw(yb, -fl, -fu, "isotonic", 5, np.random.default_rng(seed), pooled=True)),
                        ("linear_xfit", E.aipw(yb, -fl, -fu, "linear", 5, np.random.default_rng(seed), pooled=True))):
            H[m][g], S[m][g] = E.point_and_se(*args)
    return H, S


def q_draw(rng, n, N):
    Y, f, M = _C["Y"], _C["f"], _C["M"]
    il, iu = draw(rng, M, n, N)
    yl, fl, fu = Y[il], f[il], f[iu]
    seed = int(rng.integers(2 ** 32))
    out = {}
    for tau in TAUS:
        s = np.sqrt(tau * (1 - tau) / n)
        t_ = np.union1d(np.linspace(-SPAN, SPAN, G), np.linspace(-WIDE, WIDE, 21))
        lev = np.clip(tau + s * t_, 1 / (2 * n), 1 - 1 / (2 * n))
        theta = np.unique(np.quantile(yl, lev))
        H, S = quantile_methods(yl, fl, fu, theta, seed)
        for m in H:
            lo, hi, tr = inv_ci(theta, H[m], S[m], tau)
            out[(tau, m)] = (lo, hi, tr)
    return out


# ----------------------------------------------------------------------------- driver
def _chunk(args):
    kind, n, N, base, key, ch, R = args
    rng = np.random.default_rng(np.random.SeedSequence([base, key, ch]))
    return [(ols_draw if kind == "ols" else q_draw)(rng, n, N) for _ in range(R)]


def rows_ols(draws, n, N, name, theta_pool):
    d = len(theta_pool)
    rows = []
    methods = list(draws[0].keys())
    R = len(draws)
    for j in range(d):
        th = theta_pool[j]
        est = {m: np.array([x[m][0][j] for x in draws]) for m in methods}
        lo = {m: np.array([x[m][1][j] for x in draws]) for m in methods}
        hi = {m: np.array([x[m][2][j] for x in draws]) for m in methods}
        w = {m: hi[m] - lo[m] for m in methods}
        for m in methods:
            cov = ((lo[m] <= th) & (th <= hi[m])).mean()
            clo, chi = summary.mc_ci(cov, R)
            se = w[m] / (2 * Z)
            cq = np.quantile(summary.tstat(est[m], se, th), 0.95)
            r1 = sim.paired_ratio_ci(w[m], w["ppipp"], B=1000, seed=j)
            r2 = sim.paired_ratio_ci(w[m], w["ppipp_coord"], B=1000, seed=j)
            rows.append(dict(source="dataset", dataset=name, estimand=f"ols_coef{j}", info_set="f+X" if "fx" in m or m in ("classical", "ppi", "ppipp", "ppipp_coord") else "f", method=m,
                             interval_type="wald", n=n, N=N, N_over_n=N // n, n_draws=R, coverage=cov, coverage_lo=clo, coverage_hi=chi,
                             coverage_mcse=np.sqrt(cov * (1 - cov) / R), cov_ok=bool(clo <= 0.95 <= chi), under_covers=bool(chi < 0.95),
                             mean_width=w[m].mean(), width_ratio_vs_ppipp=r1[0], width_ratio_lo=r1[1], width_ratio_hi=r1[2], ref_interval="ppipp (shipped default)",
                             width_ratio_vs_ppipp_coord=r2[0], width_ratio_coord_lo=r2[1], width_ratio_coord_hi=r2[2],
                             width_matched95=2 * cq * se.mean(), bias=np.mean(est[m] - th), est_sd=est[m].std(ddof=1), mean_se=se.mean(),
                             truth=th, seed_base=SEED_BASE))
    return rows


def rows_q(draws, n, N, name, qs):
    rows = []
    R = len(draws)
    for tau in TAUS:
        th = qs[tau]
        methods = [m for (t, m) in draws[0] if t == tau]
        lo = {m: np.array([x[(tau, m)][0] for x in draws]) for m in methods}
        hi = {m: np.array([x[(tau, m)][1] for x in draws]) for m in methods}
        tr = {m: np.array([x[(tau, m)][2] for x in draws]) for m in methods}
        w = {m: hi[m] - lo[m] for m in methods}
        for m in methods:
            cov = ((lo[m] <= th) & (th <= hi[m])).mean()
            clo, chi = summary.mc_ci(cov, R)
            r1 = sim.paired_ratio_ci(w[m], w["ppipp"], B=1000, seed=int(tau * 100))
            rows.append(dict(source="dataset", dataset=name, estimand=f"quantile_{tau}", info_set="f", method=m, interval_type="inversion",
                             n=n, N=N, N_over_n=N // n, n_draws=R, coverage=cov, coverage_lo=clo, coverage_hi=chi,
                             coverage_mcse=np.sqrt(cov * (1 - cov) / R), cov_ok=bool(clo <= 0.95 <= chi), under_covers=bool(chi < 0.95),
                             mean_width=w[m].mean(), width_ratio_vs_ppipp=r1[0], width_ratio_lo=r1[1], width_ratio_hi=r1[2],
                             ref_interval="ppipp (lam-hat per theta)", grid_truncated=tr[m].mean(), truth=th, seed_base=SEED_BASE,
                             median_width=np.median(w[m])))
    return rows


def main(name, kind, outdir, workers, R, only=None):
    Y, f, X = load(name)
    _C.update(Y=Y, f=f, X=X, M=len(Y))
    if kind == "ols":
        theta_pool = np.linalg.solve(X.T @ X / len(Y), X.T @ Y / len(Y))
    else:
        qs = {t: np.quantile(Y, t) for t in TAUS}
    os.makedirs(outdir, exist_ok=True)
    tag = "" if only is None else "_n%d_N%d" % next(iter(only))
    rows = []
    for n, N in cells(len(Y), only):
        t0 = time.time()
        key = zlib.crc32(f"{name}|{kind}|{n}|{N}".encode())
        nch = int(np.ceil(R / CHUNK))
        args = [(kind, n, N, SEED_BASE, key, i, min(CHUNK, R - i * CHUNK)) for i in range(nch)]
        with mp.get_context("fork").Pool(workers) as p:
            res = p.map(_chunk, args)
        draws = [d for r in res for d in r]
        rows += rows_ols(draws, n, N, name, theta_pool) if kind == "ols" else rows_q(draws, n, N, name, qs)
        print(f"{name} {kind} n={n} N={N} R={R} {time.time() - t0:.0f}s", flush=True)
        pd.DataFrame(rows).to_csv(os.path.join(outdir, f"e8_{name}_{kind}{tag}.partial.csv"), index=False)
    pd.DataFrame(rows).to_csv(os.path.join(outdir, f"e8_{name}_{kind}{tag}.csv"), index=False)
    os.remove(os.path.join(outdir, f"e8_{name}_{kind}{tag}.partial.csv"))


if __name__ == "__main__":
    only = None                       # optional 6th argument "n:N": run that one cell only (own output file e8_<dataset>_<kind>_n<n>_N<N>.csv); same draws as in the full run
    if len(sys.argv) > 6:
        a, b = sys.argv[6].split(":")
        only = {(int(a), int(b))}
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else R_DEFAULT, only)
