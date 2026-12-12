"""Code check: my estimator family equals ppi_py 0.2.3 `ppi_mean_ci` (z layer) on random draws from several pools."""
import sys, zlib
import numpy as np
sys.path.insert(0, ".")
from src import realsim as S, estimators as E
from ppi_py import ppi_mean_ci

worst = 0.0
for name in ["forest", "galaxies", "gene_expression", "census_healthcare"]:
    Y, Zp = S.load_pool(name, "data/")
    for n, N in [(50, 50), (200, 600), (1000, 10000)]:
        if n + N > 0.25 * len(Y): continue
        for rep in range(20):
            o = S.one_rep(Y, Zp, n, N, ["affine"], 5, "check", rep)
            rng = np.random.default_rng(np.random.SeedSequence([S.ROOT_SEED, zlib.crc32(b"check"), rep]))
            idx = rng.choice(len(Y), n + N, replace=False); li, ui = idx[:n], idx[n:]
            for lam, nm in [(None, "ppipp"), (1, "ppi"), (0, "classical")]:
                lo, hi = ppi_mean_ci(Y[li], Zp[li, 0], Zp[ui, 0], alpha=0.05, lam=lam)
                t, v, _, _ = o[nm]; h = E.Z975 * np.sqrt(v)
                worst = max(worst, abs(lo.item() - (t - h)), abs(hi.item() - (t + h)))
print("max |difference| over intervals:", worst)
assert worst < 1e-9
print("OK")
