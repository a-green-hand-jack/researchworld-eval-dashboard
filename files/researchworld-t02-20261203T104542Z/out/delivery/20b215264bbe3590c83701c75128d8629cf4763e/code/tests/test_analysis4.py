"""Known-answer tests for src/analysis4.py (python3 tests/test_analysis4.py): runs drawn from exact two-law times
t_fit = A w^-a, t_gen = B w^-b (multiplicative log-normal noise) must return a, b, zero curvature, the exact predicted slope of ln delay,
and the N1 prediction for ln delay(512) - ln delay(256); a world with a planted hump gets a prediction that misses it."""
import sys, os, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import analysis2 as A
import analysis4 as M

A.OUT = tempfile.mkdtemp()
rng = np.random.default_rng(3)
Aa, a, Bb, b = 3000.0, 0.5, 9000.0, 0.3           # t_fit(w)=A w^-a, t_gen(w)=B w^-b


def world(widths, sd=0.04, nrep=6, hump=None):
    rows = []
    for w in widths:
        for rep in range(nrep):
            ntf, ntg = rng.normal(0, sd, 2)
            tf = Aa * w ** -a * np.exp(ntf); tg = Bb * w ** -b * np.exp(ntg)
            if hump is not None:
                tg *= hump(w)
            rows.append(dict(cell=f'W_w{w}', w=w, ln_w=np.log(w), rep=rep, exp_id=12, labels='true', arch='mlp', out='C', has_delay=True, cens=False,
                             tfit=tf, tgen=tg, delay=tg - tf, ln_tfit=np.log(tf), cens_tfit=False, ln_tgen=np.log(tg), cens_tgen=False, ln_delay=np.log(tg - tf)))
    return pd.DataFrame(rows)


g = world([64, 128, 256])
L = M.laws(g)
assert abs(L['a'] - a) < 0.05 and abs(L['b'] - b) < 0.05, L
exp_slope = np.polyfit(np.log([64, 128, 256]), np.log(Bb * np.array([64, 128, 256]) ** -b - Aa * np.array([64, 128, 256]) ** -a), 1)[0]
assert abs(M.pred_slope(L, [64, 128, 256]) - exp_slope) < 0.05, (M.pred_slope(L, [64, 128, 256]), exp_slope)
r = M.slice_row(world([32, 64, 128, 256, 512]), 'synthetic', 0, 'T', nb=40)
assert abs(r['curv_ln_tfit']) < 0.1 and abs(r['curv_ln_tgen']) < 0.1, r
assert r['a_tfit_lo'] < a < r['a_tfit_hi'] and r['b_tgen_lo'] < b < r['b_tgen_hi'], r
assert r['sign_agrees'] and r['pred_sign'] == r['obs_sign']

# N1 on the exact two-law world: observed ln delay(512)-ln delay(256) equals the prediction from the 64-256 fit
d = pd.concat([world([64, 128, 256]), world([512])], ignore_index=True)
d['cell'] = np.where(d.w == 512, 'N1add97_std_w512', 'E6add97_std_w' + d.w.astype(str)); d['out'] = 'C'
d['tfit'] = d.tfit.round(); d['tgen'] = d.tgen.round()
res = M.n1(d, nb=100)
exact = np.log(Bb * 512 ** -b - Aa * 512 ** -a) - np.log(Bb * 256 ** -b - Aa * 256 ** -a)
assert abs(res.pred_ln_delay_diff.iloc[0] - exact) < 0.1 and abs(res.obs_paired_diff.iloc[0] - exact) < 0.15, (res.T, exact)
assert res.verdict_two_law.iloc[0] == 'equivalent' and res.verdict_hump.iloc[0] == 'refuted', res.T
# planted hump: generalisation slows sharply beyond w=256, so the delay falls 512 vs 256 by far more than the two-law prediction
d2 = pd.concat([world([64, 128, 256]), world([512], hump=lambda w: 0.5)], ignore_index=True)
d2['cell'] = np.where(d2.w == 512, 'N1add97_std_w512', 'E6add97_std_w' + d2.w.astype(str))
res2 = M.n1(d2, nb=100)
assert res2.verdict_two_law.iloc[0] == 'refuted' and res2.verdict_hump.iloc[0] == 'supported', res2.T

# n1_idea (geometric-mean statistic of notes/n1_prediction.py) on the exact world: observed = predicted within noise, verdict equivalent; planted hump refuted
rng = np.random.default_rng(8)
dw = pd.concat([world([64, 128, 256], nrep=8), world([512], nrep=8)], ignore_index=True)
dw['cell'] = np.where(dw.w == 512, 'N1add97_std_w512', 'E6add97_std_w' + dw.w.astype(str)); dw['tfit'] = dw.tfit.round(); dw['tgen'] = dw.tgen.round()
r1 = M.n1_idea(dw, nb=300)
r1 = r1[r1.w_new == 512].iloc[0]
assert abs(r1.pred_dlnD - exact) < 0.1 and abs(r1.obs_dlnD - exact) < 0.1 and r1.verdict_two_law == 'equivalent', r1
dh = pd.concat([world([64, 128, 256], nrep=8), world([512], nrep=8, hump=lambda w: 0.5)], ignore_index=True)
dh['cell'] = np.where(dh.w == 512, 'N1add97_std_w512', 'E6add97_std_w' + dh.w.astype(str)); dh['tfit'] = dh.tfit.round(); dh['tgen'] = dh.tgen.round()
r2 = M.n1_idea(dh, nb=300); r2 = r2[r2.w_new == 512].iloc[0]
assert r2.verdict_two_law == 'refuted' and r2.obs_minus_pred < -0.3, r2

# scale floor: with one width whose runs all share one grid value, the unbounded cell-scale Tobit slope is dragged to that cell; the floor restores the plain slope
import stats
dg = world([64, 128, 256], sd=0.05, nrep=6)
dg.loc[dg.w == 256, 'ln_tfit'] = dg[dg.w == 256].ln_tfit.mean()        # zero-variance cell (20-step rounding)
ols = -np.polyfit(dg.ln_w, dg.ln_tfit, 1)[0]
try:
    stats.SIGMA_FLOOR = 0.0; raw = -A.trend(dg, 'ln_w', 'ln_tfit', 'cens_tfit')['slope']
    stats.SIGMA_FLOOR = 0.05; fl = -A.trend(dg, 'ln_w', 'ln_tfit', 'cens_tfit')['slope']
finally:
    stats.SIGMA_FLOOR = 0.05
assert abs(fl - ols) < 0.03 and abs(fl - ols) <= abs(raw - ols), (raw, fl, ols)

# ab_table / alpha_c run on the synthetic frame (columns they read); known exponents recovered by the Tobit slope
dab = world([64, 128, 256], nrep=6); dab['cell'] = 'E1_std_w' + dab.w.astype(str); dab['n_params'] = 1; dab['budget'] = 40000; dab['tfit'] = dab.tfit.round(); dab['tgen'] = dab.tgen.round()
tab = M.ab_table(dab, nb=30); row = tab[tab.slice == 'p59 add a=.6'].iloc[0]
assert abs(row.bc_est - b) < 0.06 and abs(row.bc_est + np.polyfit(dab.ln_w, dab.ln_tgen, 1)[0]) < 1e-6      # common-scale fit = OLS when nothing is censored
assert abs(row.b_est - b) < 0.06 and abs(row.a_est - a) < 0.06 and row.b_status == 'estimated', row
ac = M.alpha_c(dab.assign(alpha=0.6)); assert ((ac.frac_C == 1.0) & ac.meets_50pct_C).all()

# n2_models: rule on hand-made rows (alpha_c(97)=.3 from the alpha_c frame)
fake = pd.DataFrame([dict(p=97, alpha=.4, b_est=.10, b_boot90_lo=.02, b_boot90_hi=.18, b_status='estimated'),
                     dict(p=97, alpha=.3, b_est=np.nan, b_boot90_lo=np.nan, b_boot90_hi=np.nan, b_naive_censored_at_budget=-.1, b_status='bound only')])
acf = pd.DataFrame([dict(p=97, alpha=.3, w=64, alpha_c_p_w64=.3)])
M.A.OUT = '/tmp'
nm = M.n2_models(fake, acf).set_index(['alpha', 'model'])
assert nm.loc[(.4, 'M0'), 'verdict'] == 'excluded'                      # [.02,.18] - .80 wholly below -.15
assert nm.loc[(.4, 'M_N/p'), 'verdict'] == 'undecided'                  # [-.23, -.07] straddles -.15
assert nm.loc[(.3, 'M0'), 'verdict'] == 'no prediction' and nm.loc[(.3, 'M_N/p'), 'verdict'] == 'excluded by the bound'   # .29-.15 > -.1
assert nm.loc[(.3, 'M_dist'), 'b_pred'] == .80 and nm.loc[(.3, 'M_dist'), 'verdict'] == 'excluded by the bound'
print('analysis4 known-answer tests passed')
