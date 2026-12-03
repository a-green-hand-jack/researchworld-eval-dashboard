"""P5: TV / L1 / Hellinger / KL label scores give exactly the LAC sets; L2 matches its closed-form rule."""
import sys, numpy as np
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from comp import trackc as T
from comp.conformal import conf_quantile


def test_equivalence():
    rng = np.random.default_rng(0)
    P = rng.dirichlet(np.ones(10) * 0.3, size=6000)
    y = np.array([rng.choice(10, p=p) for p in P])
    ic = np.arange(2000)
    ref = None
    for m in ["LAC", "L1", "Hel", "KL"]:
        S = T.label_scores(m, P)
        q = conf_quantile(S[ic, y[ic]], 0.1)
        sets = S <= q
        ref = sets if ref is None else ref
        assert (sets == ref).all(), m
    S = T.label_scores("L2", P)
    q = conf_quantile(S[ic, y[ic]], 0.1)
    sets = S <= q
    rule = P >= (1 + (np.clip(P, 1e-12, None) ** 2).sum(1, keepdims=True) - q ** 2) / 2
    assert (sets == rule).mean() > 0.999


if __name__ == "__main__":
    test_equivalence(); print("OK")


def test_linf_is_lac():
    """|e_k - p|_inf = max(1-p_k, max_{j!=k} p_j) = 1-p_k because sum_{j!=k} p_j >= p_j: L_inf is also exactly LAC."""
    rng = np.random.default_rng(1)
    P = rng.dirichlet(np.ones(10) * 0.3, size=3000)
    assert np.allclose(T.label_scores("Linf", np.clip(P, 1e-12, None) / np.clip(P, 1e-12, None).sum(1, keepdims=True)), 1 - np.clip(P, 1e-12, None) / np.clip(P, 1e-12, None).sum(1, keepdims=True))
