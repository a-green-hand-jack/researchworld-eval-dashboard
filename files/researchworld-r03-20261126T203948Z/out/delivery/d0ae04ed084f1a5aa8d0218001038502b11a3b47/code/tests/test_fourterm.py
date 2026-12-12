import numpy as np
from src.fourterm import exp_err, pred_err


def _model(seed=0, N=14, r=3):
    rng = np.random.default_rng(seed); return rng.normal(size=(N, r)), rng.uniform(.1, .5, N)


def test_exp_err_matches_monte_carlo_for_oracle_and_misfit():
    Wt, pt = _model(0); Wm, pm = _model(1)
    S = np.array([0, 2, 3, 5, 7, 9]); T = np.array([1, 4, 6, 10])
    rng = np.random.default_rng(5); n = 400000
    z = rng.normal(size=(n, 3)) @ Wt.T + rng.normal(size=(n, Wt.shape[0])) * np.sqrt(pt)
    for W, p in ((Wt, pt), (Wm, pm)):
        mean, _ = __import__('src.fa', fromlist=['fa']).posterior_new(W, p, S, z[:, S]); e = mean @ W[T].T - z[:, T]
        pb, agg = exp_err(W, p, Wt, pt, S, T)
        assert abs(pb - (e ** 2).mean()) < 0.01 * pb + 1e-3 and abs(agg - (e.mean(1) ** 2).mean()) < 0.02 * agg + 1e-3


def test_oracle_error_is_a_lower_bound_and_approaches_sigma2_with_more_cells():
    Wt, pt = _model(2); Wm, pm = _model(3); T = np.array([0, 1, 2])
    S_small, S_big = np.arange(3, 6), np.arange(3, 14)
    o_s = exp_err(Wt, pt, Wt, pt, S_small, T)[0]; o_b = exp_err(Wt, pt, Wt, pt, S_big, T)[0]; sig2 = pt[T].mean()
    assert sig2 < o_b < o_s and exp_err(Wm, pm, Wt, pt, S_big, T)[0] >= o_b - 1e-12
