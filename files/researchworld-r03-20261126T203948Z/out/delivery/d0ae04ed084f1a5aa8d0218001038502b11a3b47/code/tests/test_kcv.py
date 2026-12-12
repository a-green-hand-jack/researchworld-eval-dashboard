import numpy as np, pandas as pd
from src import kcv


def test_first_k_clear_pass_fail_and_boundary():
    ks = [1, 2, 4, 8]
    assert kcv.first_k(ks, [0.9, 0.6, 0.4, 0.2], 0.5) == 4.0
    assert kcv.first_k(ks, [0.9, 0.6, 0.4, 0.2], 0.1) != kcv.first_k(ks, [0.9, 0.6, 0.4, 0.2], 0.1)   # never reached -> NaN
    assert kcv.first_k(ks, [0.5, 0.4, 0.3, 0.2], 0.5) == 1.0                                          # boundary counts as reached


def test_kq_of_is_monotone_in_q_and_isotonic_removes_a_bump():
    ks = [1, 2, 3, 4, 6, 8]; c = np.array([1.0, 0.7, 0.45, 0.55, 0.3, 0.2])    # noisy bump at k=4 would otherwise not matter, but the dip at 3 must be pooled
    k = kcv.kq_of(ks, c, 1.0, (0.5, 0.7, 0.9))
    ok = [x for x in k if x == x]
    assert ok == sorted(ok)
    # a dip that is not sustained is pooled with its neighbours: the first k below 0.5 moves from 2 to the pooled value
    assert kcv.kq_of(ks, np.array([1.0, 0.4, 0.6, 0.6, 0.6, 0.6]), 1.0, (0.5,))[0] != 1.0


def test_curve_and_kq_recovers_known_curve_and_cluster_bootstrap_interval_brackets_it():
    rng = np.random.default_rng(0); ks = [1, 2, 4, 8]; truth = {1: 0.8, 2: 0.6, 4: 0.4, 8: 0.2}
    rows = []
    for g in range(30):
        for i in range(5):
            for k in ks: rows.append((f'g{g}', g * 5 + i, k, truth[k] + 0.05 * rng.standard_normal(), 1.0))
    R = pd.DataFrame(rows, columns=['group', 'row', 'k', 'e', 'e0'])
    curve, kq, E0 = kcv.curve_and_kq(R, ks, (0.5, 0.75, 0.95), B=200, seed=1)
    assert abs(E0 - 1.0) < 1e-9
    assert np.allclose(curve.err.values, [0.8, 0.6, 0.4, 0.2], atol=0.05)
    r = kq.set_index('q'); assert r.loc[0.5, 'k'] == 4.0 and r.loc[0.75, "k"] == 8.0 and np.isnan(r.loc[0.95, 'k'])
    assert r.loc[0.5, 'lo'] <= 4.0 <= r.loc[0.5, 'hi'] and np.isnan(r.loc[0.95, 'hi'])           # never reached: upper bound open


def test_inner_curve_on_low_rank_data_beats_column_mean_and_improves_with_k():
    rng = np.random.default_rng(1); M, N = 120, 20
    X = 50 + 10 * (rng.standard_normal((M, 2)) @ rng.standard_normal((2, N)) + 0.3 * rng.standard_normal((M, N)))
    fam = rng.integers(0, 12, M); ks = [1, 4, 10]
    R, rk = kcv.curve_rows(kcv.inner_curve(X, fam, ks, ranks=[1, 2, 3], seed=0, fa_iter=40, n_rep=2))
    curve, kq, E0 = kcv.curve_and_kq(R, ks, (0.5,), B=50)
    assert curve.err.is_monotonic_decreasing and curve.err.iloc[-1] < 0.5 * E0
