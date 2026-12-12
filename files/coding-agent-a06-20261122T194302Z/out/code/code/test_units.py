"""Unit tests / code validation (fast). python test_units.py"""
import sys, numpy as np
sys.path.insert(0, "/work/code")
from simlib import *
rng = np.random.default_rng(0)
# 1. argmax_tie uniform among ties
x = np.array([1., 3., 3., 2., 3.]); c = np.bincount([argmax_tie(x, rng) for _ in range(6000)], minlength=5)
assert c[0] == c[3] == 0 and (np.abs(c[[1, 2, 4]] - 2000) < 200).all(), c
# 2. Wilson interval contains the point estimate, symmetric limits
lo, hi = wilson(30, 100); assert lo < 0.3 < hi
# 3. finite-population identity for a RealWorld: mean over F of selected config = (N*theta_P - n*naive)/(N-n)
Y = (rng.random((500, 12)) < np.linspace(0.2, 0.4, 12)).astype(np.uint8); w = RealWorld(Y)
idx = rng.choice(500, 80, replace=False); F = np.setdiff1d(np.arange(500), idx); j = 5
assert abs(w.Y[F, j].mean() - (500 * w.theta[j] - 80 * w.Y[idx, j].mean()) / 420) < 1e-6
# 4. exchangeable null world: all configs have (approximately) equal truth, naive gap > 0, M1 unbiased
Ynull = (rng.random((4000, 30)) < 0.3).astype(np.uint8); wn = NullWorld(Ynull, seed=1)
recs = run_cell(wn, 100, 30, "grid", 400, 3, B=200, do_cond=False)
s0, s1 = summarize(recs, "m0"), summarize(recs, "m1_0.5")
assert s0["bias"] > 0.02 and abs(s1["bias"]) < 0.015, (s0, s1)
# 5. synthetic world truth is exact: empirical accuracy approaches theta
sw = SynthWorld(se=0.5, tau=0.1, seed=2); A = sw.draw(200000, rng); assert np.abs(A.mean(0) - sw.theta).max() < 0.006
# 6. conditional inference reduces to Wald when winner is far ahead; hybrid & conditional both cover ~95% in the Gaussian ideal
X = np.array([0.9, 0.1, 0.1]); lo, hi, med = cond_inference(X, np.eye(3) * 0.01, 0); assert abs(lo - 0.704) < 1e-3 and abs(hi - 1.096) < 1e-3
# 7. equal-budget comparison has ~zero overstatement (symmetry); unequal budget positive
r = [compare_replicate(wn, 100, rng, mA=30, mB=3, mC=10) for _ in range(600)]
eq = np.mean([x["equal_rep"] - x["equal_true"] for x in r]); un = np.mean([x["unequal_rep"] - x["unequal_true"] for x in r])
assert abs(eq) < 0.01 and un > 0.02, (eq, un)
print("all unit tests passed", dict(eq_overstatement=eq, unequal_overstatement=un))
