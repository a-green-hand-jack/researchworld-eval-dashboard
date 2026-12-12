"""E5: price of learning g and the crossover.  DGP 'unif' of src/synth.py (f ~ U(-sqrt3,sqrt3), g exactly quadratic, so a
polynomial sieve of degree d>=2 with q=d non-constant terms is well specified).
Per repetition (paired, common draws): ppipp (PPI++ on f), pool_d (cross-fit K=5, lam=N/(n+N)), ins_d (in-sample fit, same lam),
tuned_d (cross-fit, PPI++ lambda), eff_oracle (known g)."""
import zlib
import numpy as np
from . import estimators as E
from . import synth as Sy

ROOT = 20261207


def poly_cf(f, y_l, n, K, rng, deg):
    """cross-fitted polynomial OLS in standardised f: returns oof on labeled rows, fold-avg prediction on unlabeled rows."""
    fs = (f - f.mean()) / f.std()
    B = np.vander(fs, deg + 1, increasing=True)
    Bl, Bu = B[:n], B[n:]
    perm = rng.permutation(n)
    oof = np.empty(n); coefs = []
    for te in np.array_split(perm, K):
        tr = np.setdiff1d(perm, te, assume_unique=True)
        A = Bl[tr].T @ Bl[tr] + 1e-10 * np.eye(deg + 1)
        c = np.linalg.solve(A, Bl[tr].T @ y_l[tr]); coefs.append(c)
        oof[te] = Bl[te] @ c
    return oof, Bu @ np.mean(coefs, 0)


def poly_insample(f, y_l, n, deg):
    """one OLS fit on all labeled rows; the same fit is applied to labeled (in-sample) and unlabeled rows."""
    fs = (f - f.mean()) / f.std()
    B = np.vander(fs, deg + 1, increasing=True)
    c = np.linalg.solve(B[:n].T @ B[:n] + 1e-10 * np.eye(deg + 1), B[:n].T @ y_l)
    return B[:n] @ c, B[n:] @ c


def run_cell(dgp, n, N, R, degs, K=5):
    key = f"e5|{dgp.key()}|{n}|{N}|{K}"
    names = ["ppipp", "eff_oracle"] + [f"pool_d{d}" for d in degs] + [f"ins_d{d}" for d in degs] + [f"tuned_d{d}" for d in degs]
    err = np.empty((R, len(names))); wid = np.empty((R, len(names))); cover = np.empty((R, len(names)), bool)
    rho = N / (n + N)
    for rep in range(R):
        rng = np.random.default_rng(np.random.SeedSequence([ROOT, zlib.crc32(key.encode()), rep]))
        f, g, Y = dgp.draw(rng, 1, n + N)
        f, g, Y = f[0], g[0], Y[0]
        fl, fu, Yl = f[:n], f[n:], Y[:n]
        res = []
        res.append(E.family(Yl, fl, fu, E.lam_ppipp(Yl, fl, fu), 0))
        res.append(E.family(Yl, g[:n], g[n:], rho, 0))
        pools, tuneds, ins = [], [], []
        for d in degs:
            gl_i, gu_i = poly_insample(f, Yl, n, d)
            ins.append(E.family(Yl, gl_i, gu_i, rho, 0))
            gl, gu = poly_cf(f, Yl, n, K, rng, d)
            pools.append(E.family(Yl, gl, gu, rho, 0)); tuneds.append(E.family(Yl, gl, gu, E.lam_ppipp(Yl, gl, gu), 0))
        res += pools + ins + tuneds
        for j, (t, v) in enumerate(res):
            err[rep, j] = (t - dgp.mu) ** 2; wid[rep, j] = 2 * E.Z975 * np.sqrt(v)
            cover[rep, j] = abs(t - dgp.mu) <= E.Z975 * np.sqrt(v)
    return names, err, wid, cover
