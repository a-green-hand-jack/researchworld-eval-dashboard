"""known-answer test of the helpers of analysis10 (post hoc sensitivity of the alpha test): python3 tests/test_analysis10.py"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import analysis10 as A10

C = pd.DataFrame(dict(k=[0, .5, 1.], E=[0., .2, .4]))
assert abs(A10.inv(C, .1) - .25) < 1e-12 and np.isnan(A10.inv(C, .5))
S = {a: (np.arange(8 * 5, dtype=float).reshape(8, 5), np.array([64., 96, 128, 160, 192])) for a in (.5, .8)}
v = A10.variant_slices(S, 'drop lowest'); assert v[.5][0].shape == (8, 4) and v[.5][1][0] == 96
v = A10.variant_slices(S, 'drop highest'); assert v[.8][1][-1] == 160 and v[.8][0].shape == (8, 4)
# a shifted synthetic template: the simulated D_hat of two arms shifted by log(1.25) recovers about log(1.25)
T = (np.log([64., 96, 128, 160, 192, 256, 320, 384]), 9 - 0.9 * (np.log([64., 96, 128, 160, 192, 256, 320, 384]) - np.log(160)) ** 2)
R = A10.run_world(T, 0.0, np.log(1.25), 20, 1, np.array([64., 96, 128, 160, 192, 256, 320, 384]), np.array([64., 96, 128, 160, 192, 256, 320, 384]))
assert R.both.all() and abs(R.D.mean() - np.log(1.25)) < 0.08, R.D.mean()
# location statistics (review 16): a known curve shifted by log(1.25) in ln w gives LS shift log(1.25) and the same edge shift; the argmax of a symmetric hump is its centre
ws = np.array([32., 48, 64, 96, 128, 160, 192, 256, 320, 384]); lw = np.log(ws)
f = lambda x: 9 - 0.9 * (x - np.log(160)) ** 2
m5 = f(lw); m8 = f(lw - np.log(1.25))
assert abs(A10.ls_shift(m5, lw, m8, lw) - np.log(1.25)) < 0.01
e5, e8 = A10.edge(m5, lw, .4), A10.edge(m8, lw, .4); assert abs((e8 - e5) - np.log(1.25)) < 0.05, (e5, e8)
assert abs(np.exp(e5) - 160 * np.exp(-np.sqrt(.4 / .9))) < 6                      # exact crossing 160*exp(-sqrt(.4/.9)); linear interpolation in ln w between grid widths
assert np.isnan(A10.edge(np.array([5., 4., 3.]), np.log([1., 2, 3]), .5))          # no rising limb: the first width is the maximum
# smoothed argmax (brief rev 25): of a symmetric hump it is the centre and moves by log(1.25) with a shift of log(1.25); the kernel smooth is biased on a curved hump over a log grid
# that is not symmetric about the peak (here 0.05 at h=0.5, 0.10 for the shifted copy, 0.2-0.3 at h=0.7), so the tolerance is per bandwidth: this bias is part of what 'smoothed argmax h=0.5' measures
for h, tol in ((0.35, 0.05), (0.5, 0.12)):
    a5, a8 = A10.smooth_argmax(m5, lw, h), A10.smooth_argmax(m8, lw, h)
    assert abs(a5 - np.log(160)) < tol and abs(a8 - a5 - np.log(1.25)) < tol, (h, a5, a8)
print('ok')
