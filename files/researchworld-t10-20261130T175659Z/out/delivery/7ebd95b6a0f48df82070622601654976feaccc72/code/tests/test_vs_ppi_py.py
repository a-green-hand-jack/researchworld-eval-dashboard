"""Validate the (c,u) implementations against ppi-python==0.2.3 and the algebraic equivalences claimed."""
import os, sys, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ppi_py import ppi_mean_ci, ppi_mean_pointestimate
from pwci import estimators as E, intervals as I
from pwci.data import load

rng = np.random.default_rng(1)
maxdiff = 0
for name in ["galaxies", "forest", "gene_expression"]:
    Y, f, _ = load(name)
    for n, N in [(50, 50), (100, 800), (300, 1200)]:
        idx = rng.choice(len(Y), n + N, replace=False)
        il, iu = idx[:n], idx[n:]
        y, fl, fu = Y[il], f[il], f[iu]
        for lam_name, fn, lam in [("ppi", lambda: E.ppi(y, fl, fu, 1.0), 1), ("ppi++", lambda: E.ppi_pp(y, fl, fu), None)]:
            lo, hi = I.wald(*fn(), ddof=0)
            lo2, hi2 = ppi_mean_ci(y, fl, fu, alpha=0.05, lam=lam)
            d = max(abs(lo - float(np.squeeze(lo2))), abs(hi - float(np.squeeze(hi2))))
            maxdiff = max(maxdiff, d)
            assert d < 1e-9, (name, n, N, lam_name, lo, lo2)
        # pooled-linear == unpooled-linear (same family) for matching lambda: theta identical
        lam = E.ppi_lambda(y, fl, fu)
        th_unp = np.mean(y - lam * fl) + lam * np.mean(fu)
        lam_p = lam * (n + N) / N
        th_pool = np.mean(y - lam_p * fl) + lam_p * np.mean(np.concatenate([fl, fu]))
        assert abs(th_unp - th_pool) < 1e-9
        # classical Wilson equals the closed form
        if set(np.unique(y)) <= {0.0, 1.0}:
            lo, hi = I.wilson(*E.classical(y, fl, fu))
            from statsmodels.stats.proportion import proportion_confint
            lo2, hi2 = proportion_confint(y.sum(), n, alpha=0.05, method="wilson")
            assert abs(lo - lo2) < 1e-9 and abs(hi - hi2) < 1e-9
print("ok; max |diff| vs ppi-python:", maxdiff)

# fast isotonic == sklearn isotonic
from pwci.calibrators import FastIsotonic, IsotonicSK
for name in ["forest", "galaxies"]:
    Y, f, _ = load(name)
    for n in [30, 200, 1500]:
        i = rng.choice(len(Y), n, replace=False)
        a, b = FastIsotonic().fit(f[i], Y[i]), IsotonicSK().fit(f[i], Y[i])
        g = rng.choice(f, 500)
        assert np.max(np.abs(a.predict(g) - b.predict(g))) < 1e-9
print("isotonic matches sklearn")
