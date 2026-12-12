"""Known-answer and null tests for src/analysis5.py (python3 tests/test_analysis5.py): a planted quadratic in ln w must return its vertex and be
'resolved'; a flat or convex world must not be resolved at 90% (null: the false-resolution rate of a flat world stays near 5% by seed draws);
laws fitted on slices that follow H_P exactly predict the other p exactly."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import analysis5 as M

rng = np.random.default_rng(11)


def world(widths, vertex, curv=-1.0, sd=0.25, nrep=6, seedoffset=0):
    rows = []
    for rep in range(nrep):
        common = rng.normal(0, 0.2)                    # split effect shared by the widths of one seed (paired design)
        for w in widths:
            y = 7.0 + 0.5 * curv * (np.log(w) - np.log(vertex)) ** 2 + common + rng.normal(0, sd)
            rows.append(dict(cell=f'W_w{w}', w=w, rep=rep, has_delay=True, ln_delay=y))
    return pd.DataFrame(rows)


# planted vertex recovered, interval covers it, resolved
ws = [64, 128, 256, 384, 512]
g = world(ws, 256.0)
r, B = M.describe(g, 97, nb=300)
assert r['resolved'] and abs(np.log(r['w_peak']) - np.log(256)) < 0.15, r
assert r['w_peak_lo90'] < 256 * 1.15 and r['w_peak_hi90'] > 256 / 1.15, r
# flat world: false-resolution rate near the 5% one-sided level (200 worlds, generous bound); a flat world must not produce a bound either, at the 90% level, more than ~10%
fa = fb = 0
for k in range(200):
    gg = world(ws, 256.0, curv=0.0, nrep=6)
    Y, w_, _ = M.to_matrix(gg)
    r_, _ = M.classify(Y, w_, nb=150, seed=k)
    fa += r_['status'] == 'resolved'
    fb += r_['status'] in ('bound_high', 'bound_low')
assert fa / 200 < 0.12 and fb / 200 < 0.2, (fa / 200, fb / 200)
# convex world has no peak
gc = world(ws, 256.0, curv=+1.0)
rc, _ = M.describe(gc, 97, nb=100)
assert rc['status'] != 'resolved' and np.isnan(rc['w_peak']), rc
# guard (ii) and bounds: a concave curve whose vertex lies beyond the largest width is a bound_high, never resolved; the mirror one a bound_low
gh = world([16, 24, 32, 48, 64, 96, 128, 192], 600.0, curv=-1.0, sd=0.1)
rh, _ = M.describe(gh, 43, nb=300)
assert rh['status'] == 'bound_high' and not rh['resolved'], rh
gl = world([96, 128, 192, 256, 320, 384, 512, 640], 20.0, curv=-1.0, sd=0.1)
rl, _ = M.describe(gl, 127, nb=300)
assert rl['status'] == 'bound_low', rl
# per-p rule on bounds: excluded only if the prediction +-0.4 lies on the other side; never consistent
assert M.per_p_rule('bound_high', np.log(100), None, 16, 192)[0].startswith('excluded')        # 100*e^.4 = 149 < 192
assert M.per_p_rule('bound_high', np.log(277), None, 16, 192)[0].startswith('not excluded')    # 277 above the grid: not excluded, and never consistent
assert M.per_p_rule('bound_low', np.log(400), None, 96, 640)[0].startswith('excluded')         # 400*e^-.4 = 268 > 96
assert M.per_p_rule('bound_low', np.log(100), None, 96, 640)[0].startswith('not excluded')
# s_new: both resolved, slope 1 recovered; H_K (slope 0) excluded, H_P consistent; a bound at p=43 gives a one-sided bound that excludes H_P iff the draws allow it
rg = np.random.default_rng(1)
dhi = np.log(336.) + rg.normal(0, .02, 500); dlo = np.log(114.) + rg.normal(0, .02, 500)
assert M.s_rule('resolved', 'resolved', dlo, dhi, (16, 192), (96, 640), 1.0, rg)[0] == 'consistent'
assert M.s_rule('resolved', 'resolved', dlo, dhi, (16, 192), (96, 640), 0.0, rg)[0] == 'excluded'
v, lo, hi, kind = M.s_rule('bound_high', 'resolved', None, np.log(277.) + rg.normal(0, .02, 500), (16, 192), (96, 640), 1.0, rg)   # w_43 > 192, w_127 = 277: s < .37
assert kind == 'upper bound' and v.startswith('excluded') and abs(hi - np.log(277 / 192) / np.log(127 / 43)) < 0.05, (v, hi)
assert M.s_rule('bound_high', 'resolved', None, np.log(277.) + rg.normal(0, .02, 500), (16, 192), (96, 640), 0.0, rg)[0].startswith('not excluded')
assert M.s_rule('none', 'resolved', None, dhi, (16, 192), (96, 640), 1.0, rg)[0].startswith('not scored')
# the vectorised statistic agrees with np.polyfit
y = np.array([6.0, 6.8, 7.1, 7.0, 6.9]); lwv = np.log(np.array(ws, float))
c2, c1, c0 = np.polyfit(lwv - lwv.mean(), y, 2)
cur, vert, _, _ = M.stats_of_means(y, lwv)
assert abs(cur - 2 * c2) < 1e-10 and abs(np.log(vert) - (lwv.mean() - c1 / (2 * c2))) < 1e-10
# laws: slices that follow w = 2.5 p exactly; predictions at p=127 and p=43 are exact for H_P, and H_K (p=43) and H_N (p=43) miss them by more than the margin
lw = {p: np.log(2.5 * p) for p in (59, 97, 113)}
k = M.fit_laws(lw, (59, 97, 113))
assert abs(np.exp(M.law_pred(k['H_P'], 'H_P', 127)) - 2.5 * 127) < 1e-9
assert abs(M.law_pred(k['H_K'], 'H_K', 43) - np.log(2.5 * 43)) > 0.4 and abs(M.law_pred(k['H_N'], 'H_N', 43) - np.log(2.5 * 43)) > 0.4
print('analysis5 tests passed; false-resolution rate of the flat world:', fa / 200, 'bound rate', fb / 200)
