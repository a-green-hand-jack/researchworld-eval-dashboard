"""Coverage check (synthetic, known truth) of the bootstrap-over-items CI of the corrected SD(theta_k) used by pilot_report.py.
Items have a logit difficulty ~ N(-0.7, 1.5), configurations a logit shift SD(theta)*4.3 (pt of accuracy ~ 1/4.3 logit-units*100);
`true` is the SD over configurations of the exact mean success probabilities on the drawn items.  usage: check_branch_ci.py [P K REPS]"""
import sys, numpy as np
sys.path.insert(0, "/hutian/repo/code")
from replay import noise_scale
P, K, R = (int(x) for x in sys.argv[1:4]) if len(sys.argv) > 3 else (400, 40, 60)
rng = np.random.default_rng(5)
vc = lambda Yb, k: Yb.mean(0).std(ddof=1) ** 2 - k * noise_scale(Yb) ** 2
for sd in (0.0, 1.0, 1.5, 2.5):
    cov = 0; ests = []; ups = []; tr = []
    for r in range(R):
        th = rng.normal(0, sd / 100, K) * 4.3; d = rng.normal(-0.7, 1.5, P)
        p = 1 / (1 + np.exp(-(d[:, None] + th[None, :]))); Y = (rng.random((P, K)) < p).astype(float)
        true = np.std(p.mean(0), ddof=1) * 100; tr.append(true)
        vs = np.array([vc(Y[rng.integers(0, P, P)], 2) for _ in range(200)])
        lo, hi = [np.sqrt(max(np.percentile(vs, q), 0)) * 100 for q in (5, 95)]
        cov += lo <= true <= hi; ests.append(np.sqrt(max(vc(Y, 1), 0)) * 100); ups.append(hi)
    print(f"input SD {sd}: true {np.mean(tr):.2f} pt, CI coverage {cov/R:.2f}, mean estimate {np.mean(ests):.2f}, mean upper end {np.mean(ups):.2f}")
