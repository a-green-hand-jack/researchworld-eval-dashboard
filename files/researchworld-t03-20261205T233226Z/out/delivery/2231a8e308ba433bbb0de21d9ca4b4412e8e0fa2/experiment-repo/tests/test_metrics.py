import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis"))
import numpy as np
from metrics import rbo_ext, claim_scores


def test_rbo_identity_and_disjoint():
    a = np.array([[3, 1, 2], [0, 1, 2]])
    assert abs(rbo_ext(a[:1], np.array([3, 1, 2]))[0] - 1) < 1e-12
    assert rbo_ext(np.array([[7, 8, 9]]), np.array([3, 1, 2]))[0] == 0


def test_kappa_equals_nogueira_two_sets():
    # Nogueira et al. 2018 stability for M=2 binary selections of equal size k out of d equals (ov/k - k/d)/(1-k/d)
    rng = np.random.default_rng(0); d, k = 12, 3
    for _ in range(50):
        z = np.zeros((2, d)); 
        for m in range(2): z[m, rng.choice(d, k, replace=False)] = 1
        pf = z.mean(0); kbar = z.sum(1).mean()
        var = (2 / 1) * pf * (1 - pf)  # unbiased sample variance with M=2
        stab = 1 - var.mean() / ((kbar / d) * (1 - kbar / d))
        ov = (z[0] * z[1]).sum()
        assert abs(stab - (ov / k - k / d) / (1 - k / d)) < 1e-12


def test_scores_perfect():
    ps = np.array([0.5, -0.3, 0.2, 0.01, 0.0, 0.1, 0.05, -0.04])
    s = claim_scores(ps[None, :] * 1.0, ps)
    assert s["top1"][0] == 1 and s["top3set"][0] == 1 and s["rank3exact"][0] == 1 and s["sign"][0] == 1 and s["relL2"][0] == 0


if __name__ == "__main__":
    test_rbo_identity_and_disjoint(); test_kappa_equals_nogueira_two_sets(); test_scores_perfect(); print("ok")
