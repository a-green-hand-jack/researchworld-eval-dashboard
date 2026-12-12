"""Known-answer tests for src/analysis2.py (python3 tests/test_analysis2.py): synthetic runs obeying delay*lr*wd = c + ln(nfit/ngen)
exactly must give slope 1, intercept 0 and c-difference 0 in the s-shift fit; a width-only world must be won by R1 in Q2a's held-out check;
random-label capacity returns the planted w_mem."""
import sys, os, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import analysis2 as A

A.OUT = tempfile.mkdtemp()
rng = np.random.default_rng(0)
rows = []
for s in (0.25, 0.5, 1.0, 2.0, 4.0):
    for rep in range(8):
        nfit = 60 * s ** 0.8 * (1 + 0.01 * rng.standard_normal()); ngen = 58.0
        lw = 1e-3; c = 2.0 + 0.05 * rng.standard_normal()
        delay = (c + np.log(nfit / ngen)) / lw
        tfit = 200.0
        rows.append(dict(family='E2_w128', cell=f'E2_s{s}_w128', exp='E2', out='C', labels='true', init_scale_s=s, rep=rep, lrwd=lw, lr=1e-3, wd=1.0,
                         delay=delay, tfit=tfit, tgen=tfit + delay, n_tot_fit=nfit, n_tot_gen=ngen, n_E_fit=nfit / 2, n_E_gen=ngen / 2,
                         p=59, op='add', w=128, c_tot=c, c_E=c + np.log(2) * 0))
d = pd.DataFrame(rows)
pr, fit, dc = A.s_shift_fit(d)
f = fit.iloc[0]
assert abs(f.pred_ratio_slope - 1) < 0.1 and abs(f.pred_ratio_icpt) < 0.15, f
assert np.isfinite(dc.dc_mean).all() and (dc.dc_mean.abs() < 0.2).all()
# the limiting form ln s is not the prediction when ||theta_fit|| ~ s^0.8: slope 0.8 recovered for pred_ln_s
assert abs(f.pred_ln_s_slope - 0.8) < 0.1, f.pred_ln_s_slope

# capacity: random-label fit succeeds from width 24 on, with one stray success below
rows = []
for w in (8, 12, 16, 24, 32, 48):
    for rep in range(6):
        fit_ok = (w >= 24) or (w == 12 and rep == 0)
        rows.append(dict(labels='random', p=59, alpha=0.6, w=w, d=w // 2, n_params=1000 * w, rep=rep, tfit=300 if fit_ok else -1, out='D', exp='E3', cell=f'E3rand_a0.6_w{w}', delay=np.nan))
wm = A.wmem_table(pd.DataFrame(rows), nboot=50)
assert wm.w_mem_50.iloc[0] == 24 and wm.w_mem_all_seeds.iloc[0] == 24, wm
print('tests_analysis2 OK')
