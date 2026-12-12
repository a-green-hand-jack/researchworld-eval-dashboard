"""E8 (C7, DESIGN v3-C): the age coefficient of OLS (income ~ age + sex, no intercept as in the ppi_py census example; truth = the same
OLS on all 380 091 pool rows), draws without replacement as in E3.  Estimators (all through ppi_py v0.2.3 `ppi_ols_ci`, alpha=0.05):
classical; ppi (lam=1); ppipp (scalar lam=None, the shipped baseline); ppipp_coord (lam=None, coord=0); ppipp_free_coord (same plug-in lam, no clip); and with a cross-fitted learner g
in place of the frozen prediction: eff_spline_{coord,pool} (spline in f), eff_add_{coord,pool} (additive in f and X), where `coord` = lam
power-tuned for the age coordinate and `pool` = lam N/(n+N).
Usage: OMP_NUM_THREADS=1 python3 -u scripts/run_e8.py DATA_DIR NPROC [R]   -> results/raw/e8/census_income_<n>_<N>.npz"""
import os, sys, time, zlib
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, ".")
from ppi_py import ppi_ols_ci, classical_ols_ci, ppi_ols_pointestimate
from ppi_py.ppi import _ols_get_stats, _calc_lam_glm
from src import learners as Ln
from src import realsim as S

CELLS = [(300, 3000), (1000, 10000)]
NAMES = ["classical", "ppi", "ppipp", "ppipp_coord", "ppipp_free_coord", "eff_spline_coord", "eff_spline_pool", "eff_add_coord", "eff_add_pool"]
_P = {}


def pool(ddir):
    if "d" not in _P:
        from ppi_py.datasets import load_dataset
        d = load_dataset(ddir, "census_income")
        X, Y, f = d["X"].astype(float), d["Y"].astype(float), d["Yhat"].astype(float)
        truth = np.linalg.lstsq(X, Y, rcond=None)[0][0]
        _P["d"] = (X, Y, f, truth)
    return _P["d"]


def lam_free(Xl, Yl, gl, Xu, gu, coord):
    """The same plug-in lambda as ppi_py's power tuning for `coord`, without the [0,1] clip."""
    pt = ppi_ols_pointestimate(Xl, Yl, gl, Xu, gu, lam=None, coord=coord)
    G, Gh, Ghu, H = _ols_get_stats(pt, Xl, Yl, gl, Xu, gu, w=np.ones(len(Yl)), w_unlabeled=np.ones(len(gu)), use_unlabeled=True)
    return _calc_lam_glm(G, Gh, Ghu, H, coord, clip=False)


def rep(args):
    ddir, n, N, r = args
    X, Y, f, truth = pool(ddir)
    rng = np.random.default_rng(np.random.SeedSequence([S.ROOT_SEED, zlib.crc32(f"e8|{n}|{N}".encode()), r]))
    idx = rng.choice(len(Y), n + N, replace=False); li, ui = idx[:n], idx[n:]
    Xl, Yl, Xu = X[li], Y[li], X[ui]
    out = np.empty((len(NAMES), 2))
    out[0] = [v[0] for v in classical_ols_ci(Xl, Yl, alpha=0.05)]
    g = lambda gl, gu, **kw: [v[0] for v in ppi_ols_ci(Xl, Yl, gl, Xu, gu, alpha=0.05, **kw)]
    out[1] = g(f[li], f[ui], lam=1.0)
    out[2] = g(f[li], f[ui])
    out[3] = g(f[li], f[ui], coord=0)
    out[4] = g(f[li], f[ui], lam=lam_free(Xl, Yl, f[li], Xu, f[ui], 0))
    lam_pool = N / (n + N)
    for k, kind in ((5, "spline"), (7, "add")):
        Zl = np.column_stack([f[li], Xl]); Zu = np.column_stack([f[ui], Xu])
        gl, gu, _ = Ln.crossfit_linear(Ln.LinearBasis(kind), Zl, Yl, Zu, 5, rng, np.vstack([Zl, Zu]))
        out[k] = g(gl, gu, coord=0)
        out[k + 1] = g(gl, gu, lam=lam_pool)
    return out


def chunk(a):
    return [rep(a[:3] + (r,)) for r in range(a[3], a[4])]


if __name__ == "__main__":
    ddir, nproc = sys.argv[1], int(sys.argv[2]); R = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    os.makedirs("results/raw/e8", exist_ok=True)
    truth = pool(ddir)[3]
    for n, N in CELLS:
        fn = f"results/raw/e8/census_income_{n}_{N}.npz"
        if os.path.exists(fn): continue
        t0 = time.time()
        with Pool(nproc) as p:
            parts = p.map(chunk, [(ddir, n, N, r0, min(r0 + 50, R)) for r0 in range(0, R, 50)])
        ci = np.array([x for part in parts for x in part])  # (R, M, 2)
        np.savez_compressed(fn, names=np.array(NAMES), n=n, N=N, lo=ci[..., 0], hi=ci[..., 1], truth=truth)
        print(f"{time.time()-t0:.0f}s done {fn}", flush=True)
