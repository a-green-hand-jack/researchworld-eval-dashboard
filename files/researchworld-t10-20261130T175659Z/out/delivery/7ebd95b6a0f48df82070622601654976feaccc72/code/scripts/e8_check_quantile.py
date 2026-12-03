"""Check of the E8 quantile construction: our test-inversion CI with lam=1 (`ppi`) against ppi-python's `ppi_quantile_ci` (the shipped PPI quantile interval)
on the same draws. Usage: e8_check_quantile.py DATASET [DRAWS] -> prints mean absolute endpoint difference relative to the width, and the coverage of both."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e8_ols_quantile as e
from pwci.data import load, draw
from ppi_py import ppi as P

name = sys.argv[1] if len(sys.argv) > 1 else "gene_expression"
R = int(sys.argv[2]) if len(sys.argv) > 2 else 100
Y, f, _ = load(name)
rng = np.random.default_rng(1)
n, N, tau = 300, 3000, 0.5
q = np.quantile(Y, tau)
d, cov_a, cov_b, wa, wb, empty = [], 0, 0, [], [], 0
for _ in range(R):
    il, iu = draw(rng, len(Y), n, N)
    yl, fl, fu = Y[il], f[il], f[iu]
    s = np.sqrt(tau * (1 - tau) / n)
    th = np.unique(np.quantile(yl, np.clip(tau + s * np.union1d(np.linspace(-3.5, 3.5, 61), np.linspace(-8, 8, 21)), 1 / (2 * n), 1 - 1 / (2 * n))))
    H, S = e.quantile_methods(yl, fl, fu, th, 0)
    lo, hi, _t = e.inv_ci(th, H["ppi"], S["ppi"], tau)
    try:
        a, b = P.ppi_quantile_ci(yl, fl, fu, tau, alpha=0.05)
    except IndexError:        # the shipped function finds no accepted grid point (quantile at an atom of Y): no interval
        empty += 1
        continue
    a, b = float(np.ravel(a)[0]), float(np.ravel(b)[0])
    d.append((abs(lo - a) + abs(hi - b)) / 2 / (b - a))
    cov_a += lo <= q <= hi
    cov_b += a <= q <= b
    wa.append(hi - lo)
    wb.append(b - a)
print(f"{name} tau={tau} n={n} N={N} draws={R}: mean |endpoint diff|/width = {np.mean(d):.4f}; coverage ours {cov_a / (R - empty):.3f} shipped {cov_b / (R - empty):.3f} (of the {R - empty} draws where the shipped function returns an interval; {empty} draws it returns none); mean width ours {np.mean(wa):.4f} shipped {np.mean(wb):.4f}")
