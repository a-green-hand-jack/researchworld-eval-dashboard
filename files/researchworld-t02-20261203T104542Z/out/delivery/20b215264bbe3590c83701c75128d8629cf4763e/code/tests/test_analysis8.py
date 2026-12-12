"""known-answer tests of the plateau location of analysis8 (synthetic curves, no data): python3 tests/test_analysis8.py"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import analysis8 as P

ws = np.array([16., 32, 64, 128, 256, 512]); lw = np.log(ws)
# flat top over 32..128, falling sides: level max-u = 0.9 with u = 0.1 -> edges between 16 and 32 and between 128 and 256
m = np.array([0.0, 1.0, 1.0, 1.0, 0.0, -1.0])
c, el, er, cl, cr, n = P.plateau(m, lw, 0.1)
assert not cl and not cr and n == 3
# the line through (ln16, 0) and (ln32, 1) reaches 0.9 at ln16 + 0.9 ln2; the line through (ln128, 1), (ln256, 0) reaches 0.9 at ln128 + 0.1 ln2
assert abs(el - (np.log(16) + 0.9 * np.log(2))) < 1e-12 and abs(er - (np.log(128) + 0.1 * np.log(2))) < 1e-12
assert abs(c - np.exp((el + er) / 2)) < 1e-12
# symmetric in ln w: a curve and its mirror image give centres whose product is the product of the end widths
c2 = P.plateau(m[::-1], lw[::-1] * -1 + 0, 0.1)[0]
assert abs(np.log(c) + np.log(c2) ) < 1e-9
# plateau reaching the slice start is flagged and the edge is the slice start
m2 = np.array([1.0, 1.0, 0.9, 0.0, -1.0, -2.0])
c, el, er, cl, cr, n = P.plateau(m2, lw, 0.2)
assert cl and not cr and abs(el - lw[0]) < 1e-12
# a single peak with a large level shift: plateau = the peak width +- the interpolated sides, centre inside the neighbours
m3 = np.array([0.0, 0.0, 5.0, 0.0, 0.0, 0.0]); c, *_ = P.plateau(m3, lw, 0.5)
assert 32 < c < 128 and abs(np.log(c) - np.log(64)) < 1e-9
# pooled SE: two widths, sd 1 each, n = 4 -> u = 1/2
Y = np.array([[0., 1], [2, 3], [0, 1], [2, 3]]); u, s, nm = P.pooled_se(Y)
assert abs(s - np.sqrt(4 / 3)) < 1e-12 and nm == 4 and abs(u - s / 2) < 1e-12
print('analysis8 tests pass')
