"""Volume estimators vs brute-force quadrature on the 3-simplex, and closed forms."""
import sys, numpy as np
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from comp import geometry as G, volumes as V


def grid(n=1500):
    a = (np.arange(n) + 0.5) / n
    A, B = np.meshgrid(a, a)
    m = A + B < 1
    y = np.stack([A[m], B[m], 1 - A[m] - B[m]], -1)
    return y, 1.0 / n ** 2  # cell area in dy (first two coordinates)


def test_metric_vs_grid():
    rng = np.random.default_rng(0)
    y, cell = grid()
    for yh in (np.array([[0.5, 0.3, 0.2]]), np.array([[0.9, 0.08, 0.02]])):
        for name, r in (("L1", 0.3), ("L2", 0.15), ("Linf", 0.1), ("Hel", 0.25), ("KL", 0.1)):
            ins = V.metric_dist(name, yh, y) <= r
            vl = np.log(ins.sum() * cell)
            vA = np.log((ins / (np.sqrt(3) * y.prod(1))).sum() * cell)  # dz = dy/(sqrt(D) prod y)
            L, A, c, Ad = V.vol_metric(name, yh, np.array([r]), rng, N=20000)
            touch = (y[ins].min(1) < 1e-3).any()
            print(name, yh[0, 0], "logV_L grid %.4f mc %.4f | A grid %.3f mc %.3f clip %.2f" % (vl, L[0], vA, A[0], c[0]))
            assert abs(vl - L[0]) < 0.03, (name, vl, L)
            if np.isfinite(A[0]):
                assert abs(vA - A[0]) < 0.08 and not touch
            else:
                assert touch or c[0] > 0


def test_ilr_vs_grid_and_closed_form():
    rng = np.random.default_rng(1)
    y, cell = grid()
    z = G.ilr(y)
    yh = np.array([[0.5, 0.3, 0.2]])
    zc = G.ilr(yh)
    for p, r, Lm in ((2, 0.5, np.eye(2)), (1, 0.7, np.eye(2)), (np.inf, 0.4, np.diag([1.0, 2.0])), (2, 0.5, np.array([[1.0, 0.0], [0.5, 2.0]]))):
        Lz = (z - zc) @ Lm.T
        nr = np.linalg.norm(Lz, ord=p, axis=1) if p != np.inf else np.abs(Lz).max(1)
        ins = nr <= r
        vl = np.log(ins.sum() * cell)
        L, A, Ad = V.vol_ilr(Lm, p, yh, np.array([r]), rng, N=40000)
        print("ilr", p, "L grid %.4f mc %.4f" % (vl, L[0]), "A mc %.4f" % A[0])
        assert abs(vl - L[0]) < 0.03
    # closed form: Aitchison volume of ILR-L2 ball = V_{D-1} r^{D-1}
    for D in (3, 5, 10):
        yh = G.closure(rng.uniform(0.1, 1, size=(1, D)))
        r = 0.7
        L, A, Ad = V.vol_ilr(np.eye(D - 1), 2, yh, np.array([r]), rng, N=20000)
        cf = G.ball_logvol(D - 1) + (D - 1) * np.log(r)
        print("D", D, "A mc", A[0], "closed", cf)
        assert abs(A[0] - cf) < 0.02


if __name__ == "__main__":
    test_metric_vs_grid()
    test_ilr_vs_grid_and_closed_form()
    print("OK")


def test_vertex_corner_closed_form():
    """L1 ball around a vertex-like centre = corner of the simplex: Lebesgue volume (r/2)^(D-1)/(D-1)!  (MIS estimator)."""
    from scipy.special import gammaln
    rng = np.random.default_rng(0)
    for D in (3, 5, 10):
        yh = np.full((1, D), 1e-9); yh[0, 0] = 1; yh /= yh.sum()
        for r in (0.05, 0.5):
            got = V.vol_metric_mis("L1", yh, np.array([r]), rng, n=800)[0][0]
            assert abs(got - ((D - 1) * np.log(r / 2) - gammaln(D))) < 0.25, (D, r, got)


def test_mis_finite_with_exact_zero_coordinates():
    """Regression: a proposal sample with an exact zero coordinate (gamma underflow) used to give +inf log densities
    and NaN volumes; the estimator must stay finite and agree with the same call without the zeros."""
    a = np.array([0.02, 0.02, 0.02, 0.02])
    def own_zero(n):
        Y = np.random.default_rng(5).dirichlet(np.ones(4), size=n)
        Y[: n // 10, 0] = 0.0
        return Y / Y.sum(-1, keepdims=True)
    yhat = np.array([0.4, 0.3, 0.2, 0.1])
    ind = lambda Y: Y[:, 0] >= 0.0
    out = V.vol_region_mis(ind, yhat, np.eye(3) * 0.3, 10.0, np.random.default_rng(1), n=300,
                           own=(own_zero, lambda Y: V.dirichlet_logpdf_L_(Y, a)))
    assert np.isfinite(out[0]) and np.isfinite(out[2])
    assert abs(out[0] - np.log(1 / 6)) < 0.3  # whole simplex: volume 1/(D-1)! under dy


def test_mis_dirichlet_hpd_d10_vs_self_importance():
    """D=10 Dirichlet HPD with tiny parameters (the setting where the MIS effective-sample-size fraction is ~0):
    vol{f>=t} = E_f[1{f>=t}/f] by brute-force sampling from f itself; the MIS estimate must agree."""
    from scipy.special import logsumexp
    a = np.array([2, .3, .3, .1, .1, .1, .05, .05, .05, .05])
    rng = np.random.default_rng(0)
    Y = np.maximum(rng.dirichlet(a, size=600_000), 1e-300)
    lf = V.dirichlet_logpdf_L_(Y, a)
    t = np.quantile(lf, 0.1)
    ref = logsumexp(-lf[lf >= t]) - np.log(len(Y))
    r = np.random.default_rng(3)
    est = V.vol_region_mis(lambda Z: V.dirichlet_logpdf_L_(Z, a) >= t, a / a.sum(), np.eye(9) * 0.3, 60.0, r, n=400,
                           own=(lambda m: np.maximum(r.dirichlet(a, size=m), 1e-300), lambda Z: V.dirichlet_logpdf_L_(Z, a)))[0]
    assert abs(est - ref) < 0.8
