import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from compconf.geometry import helmert, log_measure, zmap
from compconf.generators import make_generator, feature_sampler
from compconf.volume import SimplexIS
from compconf.conformal import Calib, beta_cdf_coverage


def grid3(n=2000):
    a = (np.arange(n) + 0.5) / n
    p1, p2 = np.meshgrid(a, a)
    m = (p1 + p2) < 1
    return np.stack([p1[m], p2[m], 1 - p1[m] - p2[m]], 1), 1.0 / n ** 2


def test_helmert():
    for K in (3, 10):
        H = helmert(K)
        assert np.allclose(H @ H.T, np.eye(K - 1)) and np.allclose(H.sum(1), 0)


def test_measure_closed_forms():
    P, _ = grid3(60)
    K = 3
    assert np.allclose(log_measure(P, 1.0), 0.5 * np.log(K))                      # Lebesgue (affine image)
    # lam = 1/2: independent finite-difference Jacobian of the chart p_{1:K-1} -> z_{1/2}
    for lam in (0.5, 0.25):
        for p in P[:5]:
            def z(q):
                return zmap(np.append(q, 1 - q.sum()), lam)
            J = np.stack([(z(p[:2] + h) - z(p[:2] - h)) / 2e-6 for h in 1e-6 * np.eye(2)], 1)
            assert abs(np.log(abs(np.linalg.det(J))) - log_measure(p, lam)) < 1e-6
    r = log_measure(P, 0.0) + np.log(P).sum(1)
    assert np.allclose(r, r[0])                                                    # prod p^(-1)  (ilr Lebesgue)


def test_isometry_at_barycentre():
    K = 4
    c = np.full(K, 1.0 / K)
    e = 1e-6 * np.array([1, -1, 0, 0.0])
    for lam in (0.0, 0.5, 1.0):
        d = np.linalg.norm(zmap(c + e, lam) - zmap(c, lam))
        assert abs(d / np.linalg.norm(e) - 1) < 1e-4


def test_densities_integrate_to_one():
    """Total mass of each conditional density, by importance sampling over the simplex (copes with boundary singularities)."""
    rng = np.random.default_rng(0)
    for kind, th in [("LN-hom", 0.5), ("LN-het", 0.5), ("DIR", 0.3), ("DIR", 0.8), ("MIX", 0.7)]:
        g = make_generator(kind, th)
        x = rng.uniform(-1, 1, (1, 3))
        yh = g.sample(x, rng)[0]
        IS = SimplexIS(yh, 200000, rng)
        mass = np.exp(g.logpdf(IS.P, np.repeat(x, len(IS.P), 0)) - IS.logq).mean()
        assert abs(mass - 1) < 0.03, (kind, th, mass)


def test_dm_pmf_sums_to_one():
    g = make_generator("DM", 0.5, N=12)
    X = np.random.default_rng(0).uniform(-1, 1, (4, 3))
    assert np.allclose(np.exp(g.logpmf(g.lattice(), X)).sum(1), 1)


def test_is_volume_vs_grid():
    P, cell = grid3(2500)
    yh = np.array([0.5, 0.3, 0.2])
    rng = np.random.default_rng(1)
    IS = SimplexIS(yh, 40000, rng)
    for lam in (0.5, 1.0):
        R = 0.15
        for m in (0.5, 1.0):
            dg = np.linalg.norm(zmap(P, lam) - zmap(yh, lam), axis=1)
            vg = (np.exp(log_measure(P, m)) * (dg <= R)).sum() * cell
            di = np.linalg.norm(zmap(IS.P, lam) - zmap(yh, lam), axis=1)
            v, _, _ = IS.volume(di <= R, m)
            assert abs(v / vg - 1) < 0.03


def test_beta_law_of_conditional_coverage():
    """Given the calibration set, coverage of a continuous-score split region is Beta(k, n+1-k)."""
    from scipy.stats import kstest
    rng = np.random.default_rng(3)
    n, alpha, pits = 50, 0.1, []
    for _ in range(300):
        s = rng.exponential(size=n)
        cal = Calib(s, rng.random(n), alpha, True)
        cov = 1 - np.exp(-cal.qs)  # exact coverage of {s <= qs} for Exp(1) scores
        pits.append(beta_cdf_coverage(cov, n, alpha))
    assert kstest(pits, "uniform").pvalue > 0.01


def test_randomised_ties_exact_marginal():
    """Atomic scores: with randomised ties marginal coverage is exactly 1-alpha; plain split is conservative."""
    rng = np.random.default_rng(5)
    n, alpha, reps = 30, 0.1, 6000
    pmf = np.array([0.4, 0.3, 0.2, 0.1])
    vals = np.arange(4.0)
    cov_r, cov_p = [], []
    for _ in range(reps):
        s = rng.choice(vals, size=n, p=pmf)
        cr = Calib(s, rng.random(n), alpha, True)
        cp = Calib(s, rng.random(n), alpha, False)
        cov_r.append((pmf * cr.include_prob(vals)).sum())
        cov_p.append((pmf * cp.include_prob(vals)).sum())
    assert abs(np.mean(cov_r) - (1 - alpha)) < 0.006
    assert np.mean(cov_p) > np.mean(cov_r) + 0.01
