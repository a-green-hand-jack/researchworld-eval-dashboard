import numpy as np
from src.rules import first_k, kstar_threshold

def test_clear_pass():
    assert first_k([1, 2, 4, 8], [3, 2, 1.04, 1.0], kstar_threshold(1.0, .05)) == 4

def test_never_reached_is_nan():
    assert np.isnan(first_k([1, 2, 4], [3, 2, 1.5], kstar_threshold(1.0, .1)))

def test_borderline_inclusive():
    assert first_k([1, 2], [2, 1.1], 1.1) == 2

def test_non_monotone_takes_first_crossing():
    assert first_k([1, 2, 3, 4], [2, 1.0, 1.5, 1.0], 1.05) == 2

def test_direction_only_below():
    assert first_k([1, 2, 3], [0.5, 0.4, 0.3], 1.0) == 1

def test_cost_aware_greedy_reduces_to_greedy_at_equal_cost_and_prefers_cheap():
    from src import design
    rng = np.random.default_rng(0); W = rng.normal(size=(12, 3)); psi = np.full(12, .3); cand = list(range(2, 12)); T = [0, 1]
    assert design.order_greedy_A(W, psi, cand, T) == design.order_greedy_A(W, psi, cand, T, cost=np.full(12, 5.0))
    cost = np.ones(12); first = design.order_greedy_A(W, psi, cand, T)[0]; cost[first] = 1e6
    assert design.order_greedy_A(W, psi, cand, T, cost=cost)[0] != first
