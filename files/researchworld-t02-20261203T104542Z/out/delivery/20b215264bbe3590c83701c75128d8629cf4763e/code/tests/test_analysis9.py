"""known-answer test of the final scoring of analysis9 (synthetic arms with a known plateau shift, no data): python3 tests/test_analysis9.py"""
import sys, os, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import analysis9 as A9

LA = A9.LA
ws5 = np.array([32, 48, 64, 96, 128, 160, 192, 256, 320, 384.]); ws8 = np.array([64, 96, 128, 160, 192, 256, 320, 384.])


def arm(alpha, ws, w_peak, seed0, n=8, noise=0.05, bad=()):
    rng = np.random.default_rng(seed0); rows = []
    for w in ws:
        for r in range(n):
            y = 9.0 - 0.9 * (np.log(w / w_peak)) ** 2 + rng.normal(0, noise)
            rows.append(dict(cell=f'A71add_a{alpha}_w{int(w)}', labels='true', arch='mlp', p=71, alpha=alpha, s=1.0, wd=1.0, w=w, rep=r, out='D' if (int(w), r) in bad else 'C', ln_delay=y))
    return pd.DataFrame(rows)


odir = tempfile.mkdtemp()
pd.DataFrame([dict(frac=.5, w_mem_5=48., lo_5=40., w_mem_8=72., lo_8=64.)]).to_csv(f'{odir}/a9_hm_range.csv', index=False)
pd.DataFrame([dict(p=71, w_hat=175.3)]).to_csv(f'{odir}/n5_plateau_slices.csv', index=False)
ks = A9.K_GRID
pd.DataFrame([dict(world=f'k={k}', k_world=k, E_D_hat=k * LA) for k in ks] + [dict(world='M_meas', k_world=np.nan, E_D_hat=np.log(72 / 48)), dict(world='M_lo', k_world=np.nan, E_D_hat=np.log(64 / 48)), dict(world='M_c3', k_world=np.nan, E_D_hat=np.log(64 / 40)), dict(world='M_hi', k_world=np.nan, E_D_hat=np.log(72 / 40))]).to_csv(f'{odir}/a9_calibration.csv', index=False)
A9.RULE = 't95'
# truth: peak at 150 (alpha .5) and 150 * (1.6)^0.5 (alpha .8) -> k = 0.5, D = 0.235
d = pd.concat([arm(.5, ws5, 150., 1, bad={(32, 0), (32, 5)}), arm(.8, ws8, 150 * 1.6 ** 0.5, 2)])
S, sl, third = A9.final(d, odir, nb=400)
r = S[S.statistic == 'quadratic vertex w_hat'].iloc[0]
assert sl.loc[0, 'start'] == 48 and sl.loc[0, 'n_not_C_by_width'].startswith('32:2'), sl     # a width with non-C runs is below the slice
assert abs(r.w5 - 150) < 8 and abs(r.w8 - 150 * 1.6 ** 0.5) < 10, (r.w5, r.w8)
assert abs(r.k_hat_raw - 0.5) < 0.25, r.k_hat_raw
assert r.lo <= r.D <= r.hi and r.H_P_verdict == 'excluded' and r.H_sqrt_verdict == 'consistent', r.to_dict()
# not scored: all arm .5 widths have a non-C run at the widest width -> no slice
d2 = pd.concat([arm(.5, ws5, 150., 1, bad={(384, 0)}), arm(.8, ws8, 150., 2)])
S2, sl2, _ = A9.final(d2, odir, nb=100)
assert sl2.loc[0, 'status'] == 'not scored' and S2.iloc[0].status.startswith('not scored'), (sl2, S2)
# floor: a slice with < 2 widths below the lowest law prediction is not scored (arm .8 starting above 160)
d3 = pd.concat([arm(.5, ws5, 150., 1), arm(.8, ws8, 150., 2, bad={(w, 0) for w in (64, 96, 128, 160, 192, 256)})])
_, sl3, _ = A9.final(d3, odir, nb=100)
assert sl3.loc[1, 'status'] == 'not scored', sl3
# calibration inversion: E[D|k] = k LA  =>  k_from_D(0.5*LA) = 0.5
assert abs(A9.k_from_D(odir, 0.5 * LA) - 0.5) < 1e-9
print('analysis9 tests pass')
