"""Unit tests: our estimators against ppi_py and basic identities. Run: python -I code/test_lib.py (from /work)."""
import sys; sys.path.insert(0, "/work/code")
import numpy as np
from ppi_py import ppi_mean_ci
import ppilib as P

rng = np.random.default_rng(1)
for trial in range(20):
    n, N = int(rng.integers(30, 400)), int(rng.integers(200, 5000))
    z = rng.normal(size=n + N)
    f = 2 * z + 1 + (trial % 3) * 0.3 * rng.normal(size=n + N)
    y = 0.7 * f + 0.5 * z ** 2 + rng.normal(size=n + N)
    Y, ZL, ZU = y[:n], f[:n, None], f[n:, None]
    ref1 = ppi_mean_ci(Y, f[:n], f[n:], alpha=0.05, lam=1)
    ref2 = ppi_mean_ci(Y, f[:n], f[n:], alpha=0.05)
    a = P.ppi_z(Y, ZL, ZU); b = P.ppipp_z(Y, ZL, ZU)
    assert np.allclose([a[1], a[2]], [ref1[0][0], ref1[1][0]]), (a, ref1)
    assert np.allclose([b[1], b[2]], [ref2[0][0], ref2[1][0]]), (b, ref2)
    # generic code path with dfcorr=False reproduces ppi_py when lambda lies in [0,1]
    c = P.control_variate(Y, ZL, ZU, mode="ppi++", dfcorr=False)
    if 0 <= (np.cov(f[:n], Y, ddof=0)[0, 1] / ((1 + n / N) * np.var(f, ddof=1))) <= 1:
        assert np.allclose([c[1], c[2]], [ref2[0][0], ref2[1][0]]), (c, ref2)
    # classical == ppi_py with lam=0 up to t vs z -> compare centres only
    assert np.isclose(P.classical_t(Y, ZL, ZU)[0], Y.mean())
    # a basis containing f reproduces estimator invariances: affine map of f changes nothing
    d = P.basis_ppi("spline", df=3)(Y, np.c_[3 * ZL[:, 0] - 5], np.c_[3 * ZU[:, 0] - 5])
    e = P.basis_ppi("spline", df=3)(Y, ZL, ZU)
    assert np.allclose(d, e), (d, e)
# binary predictor: any basis of a 0/1 variable is equivalent to linear -> same interval
f = (rng.random(2000) < 0.3).astype(float); y = (rng.random(2000) < 0.1 + 0.7 * f).astype(float)
Y, ZL, ZU = y[:300], f[:300, None], f[300:, None]
lin = P.ppipp_t(Y, ZL, ZU); sp = P.basis_ppi("spline", df=5)(Y, ZL, ZU); bn = P.basis_ppi("bins", nbins=10)(Y, ZL, ZU)
assert np.allclose(lin, sp) and np.allclose(lin, bn), (lin, sp, bn)
# 'ols' mode with K=1 and lambda=1 residual: theta = mean_L(Y - b f) + mean_U(b f)
th = P.control_variate(Y, ZL, ZU, mode="ols")[0]; b = np.cov(ZL[:, 0], Y, ddof=0)[0, 1] / ZL[:, 0].var()
assert np.isclose(th, (Y - b * ZL[:, 0]).mean() + b * ZU[:, 0].mean())
print("all tests passed")
