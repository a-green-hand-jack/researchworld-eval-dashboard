"""Oracle volumes (importance sampling from P) vs closed form (LN, Aitchison) and grid (Dirichlet, D=3)."""
import sys, numpy as np
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from scipy.stats import chi2
from comp import geometry as G
from comp.dgp import DGP, Cell
from comp.synth import oracle_logvols


def test_ln_closed_form():
    rng = np.random.default_rng(0)
    for D in (3, 5, 10):
        g = DGP(Cell(family="ln", D=D, regime="moderate", het=0.0))
        x1 = np.zeros(3)
        s = g.sig(x1[None])[0]
        levels = np.array([0.9, 0.5])
        o = oracle_logvols(g, x1, 40000, rng, levels)
        d = D - 1
        for lev, v in zip(levels, o["A"]):
            r = s * np.sqrt(chi2.ppf(lev, d))
            cf = G.ball_logvol(d) + d * np.log(r)
            print("D", D, "lev", lev, "IS %.3f closed %.3f" % (v, cf))
            assert abs(v - cf) < 0.15


def test_dirichlet_grid_D3():
    rng = np.random.default_rng(1)
    for reg in ("interior", "boundary"):
        g = DGP(Cell(family="dir", D=3, regime=reg, het=0.0))
        x1 = np.array([0.2, -0.3, 0.5])
        n = 2000
        a = (np.arange(n) + 0.5) / n
        A, B = np.meshgrid(a, a)
        m = A + B < 1
        y = np.stack([A[m], B[m], 1 - A[m] - B[m]], -1)
        cell = 1.0 / n ** 2
        xx = np.repeat(x1[None], len(y), 0)
        lL = g.logf_L(xx, y)
        lA = g.logf_A(xx, y)
        for meas, lf, w in (("L", lL, np.ones(len(y))), ("A", lA, 1 / (np.sqrt(3) * y.prod(1)))):
            f = np.exp(lL)
            order = np.argsort(-lf)
            mass = np.cumsum(f[order] * cell)
            vol = np.cumsum(w[order] * cell)
            if mass[-1] < 0.995:
                continue  # grid misses the mass of a boundary-singular density; levels would be biased
            for lev in (0.9, 0.6):
                k = np.searchsorted(mass, lev)
                if k >= len(mass):
                    continue  # grid cannot resolve the mass of a boundary-singular density
                o = oracle_logvols(g, x1, 80000, rng, np.array([lev]))
                print(reg, meas, lev, "grid %.3f IS %.3f" % (np.log(vol[k]), o[meas][0]))
                assert abs(np.log(vol[k]) - o[meas][0]) < 0.12


if __name__ == "__main__":
    test_ln_closed_form(); test_dirichlet_grid_D3(); print("OK")
