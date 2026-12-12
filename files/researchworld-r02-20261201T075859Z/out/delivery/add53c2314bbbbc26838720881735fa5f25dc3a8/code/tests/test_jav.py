"""Volumes and boundary test of the Javanmardi et al. scores (ordinal Wasserstein-1, 1 - <yhat, y>)."""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from math import factorial
from comp import volumes as V


def mis_logvolL(name, yh, q, D, seed=0):
    rng = np.random.default_rng(seed)
    ind = lambda Y: V.jav_score(name, yh[None], Y) <= q
    return V.vol_region_mis(ind, yh, np.eye(D - 1) * 0.3, 20.0, rng, n=4000)[0]


def brute_logvolL(name, yh, q, D, N=1_000_000, seed=1):
    Y = np.random.default_rng(seed).dirichlet(np.ones(D), size=N)
    return np.log((V.jav_score(name, yh[None], Y) <= q).mean()) - np.log(factorial(D - 1))


def test_ws_interval_closed_form_D2():
    # D=2: W1 = |y1 - yhat1|, Lebesgue measure on y1: interval of length min(1, y+q) - max(0, y-q)
    for y1, q in [(0.3, 0.1), (0.05, 0.2), (0.9, 0.3)]:
        yh = np.array([y1, 1 - y1])
        exact = np.log(min(1, y1 + q) - max(0, y1 - q))
        assert abs(mis_logvolL("jav_ws", yh, q, 2) - exact) < 0.05


def test_mis_vs_bruteforce():
    rng = np.random.default_rng(3)
    for D in (3, 5):
        for name in ("jav_ws", "jav_inner"):
            yh = rng.dirichlet(np.ones(D) * 2)
            qs = np.quantile(V.jav_score(name, yh[None], rng.dirichlet(np.ones(D), 4000)), 0.3)
            assert abs(mis_logvolL(name, yh, qs, D) - brute_logvolL(name, yh, qs, D)) < 0.15, (D, name)


def test_ws_boundary_flag_against_sampling():
    rng = np.random.default_rng(5)
    D = 4
    for _ in range(12):
        yh = rng.dirichlet(np.ones(D) * 3)
        # dense sample of the boundary: points with one coordinate set to 0
        B = rng.dirichlet(np.ones(D), size=200000)
        B[np.arange(len(B)), rng.integers(0, D, len(B))] = 0
        B /= B.sum(1, keepdims=True)
        m = V.jav_score("jav_ws", yh[None], B).min()
        assert V.jav_touches_boundary("jav_ws", yh, m + 0.02)
        assert not V.jav_touches_boundary("jav_ws", yh, m - 0.02) or m < 0.02
