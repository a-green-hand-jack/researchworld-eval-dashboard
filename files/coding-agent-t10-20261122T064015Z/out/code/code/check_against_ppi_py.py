"""Check that our classical / PPI / PPI++ implementations equal ppi-python 0.2.3 on random data."""
import numpy as np, sys
sys.path.insert(0, "/work/code")
import ppilib as P
from ppi_py import ppi_mean_ci, classical_mean_ci
rng = np.random.default_rng(0)
maxdiff = 0
d = np.load("/work/data/galaxies.npz")
for t in range(20):
    n, N = int(rng.integers(30, 800)), int(rng.integers(500, 5000))
    iL, iU = rng.integers(len(d["Y"]), size=n), rng.integers(len(d["Y"]), size=N)
    Y, fL, fU = d["Y"][iL].astype(float), d["Yhat"][iL], d["Yhat"][iU]
    for name, ref in [("classical", classical_mean_ci(Y, alpha=0.05)),
                      ("ppi", ppi_mean_ci(Y, fL, fU, alpha=0.05, lam=1)),
                      ("ppipp", ppi_mean_ci(Y, fL, fU, alpha=0.05))]:
        e, s = getattr(P, name)(Y, fL, fU)[:2]
        lo, hi = ref
        maxdiff = max(maxdiff, abs(e - P.Z * s - float(np.squeeze(lo))), abs(e + P.Z * s - float(np.squeeze(hi))))
print("max abs endpoint difference vs ppi_py over 20 random draws x 3 methods:", maxdiff)
