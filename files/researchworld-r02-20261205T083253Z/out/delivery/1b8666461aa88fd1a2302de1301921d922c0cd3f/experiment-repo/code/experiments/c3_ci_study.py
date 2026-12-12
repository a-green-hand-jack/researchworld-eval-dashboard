"""C3 / H5: which confidence statement answers which question. Known-truth simulation with exchangeable continuous scores,
where the coverage given one calibration set is V ~ Beta(k, n+1-k), k = ceil((n+1)(1-alpha)) (Vovk 2012), and the test-set
coverage is C | V ~ Binomial(m, V).  Output: results/c3_ci_study.csv"""
import numpy as np, pandas as pd, itertools
from scipy.stats import beta, betabinom, norm, t as tdist

rng = np.random.default_rng(20261205)
def wilson(c, m, z=1.959964):
    p = c / m; d = 1 + z * z / m; ctr = (p + z * z / (2 * m)) / d; h = z * np.sqrt(p * (1 - p) / m + z * z / (4 * m * m)) / d
    return ctr - h, ctr + h

rows = []; B = 20000
for n, alpha, m in itertools.product((20, 50, 100, 200, 500, 2000), (0.05, 0.1, 0.2), (1000, 10000)):
    k = int(np.ceil((n + 1) * (1 - alpha)))
    if k > n: continue
    T = k / (n + 1)          # E[V]: expected coverage over calibration draws
    V = rng.beta(k, n + 1 - k, B); C = rng.binomial(m, V)
    lo, hi = wilson(C, m)
    r = dict(n_cal=n, alpha=alpha, m_test=m, k=k, target_overdraw=T, overcoverage_vs_nominal=T - (1 - alpha), sd_V=float(np.sqrt(V.var())),
             sd_binom=float(np.sqrt(T * (1 - T) / m)))
    # Q-A: does the test-only Wilson CI (single calibration draw) contain the over-draw expected coverage T?
    r["A_testonly_contains_T"] = float(((lo <= T) & (T <= hi)).mean())
    r["A_testonly_contains_nominal"] = float(((lo <= 1 - alpha) & (1 - alpha <= hi)).mean())
    r["A_width"] = float((hi - lo).mean())
    # Q-B: Beta-binomial 95% band for C/m under the guarantee: how often does a VALID method fall outside it (should be 5%)
    bl, bh = betabinom.ppf(0.025, m, k, n + 1 - k) / m, betabinom.ppf(0.975, m, k, n + 1 - k) / m
    r["B_bb_band_lo"], r["B_bb_band_hi"] = float(bl), float(bh)
    r["B_valid_outside_bb_band"] = float(((C / m < bl) | (C / m > bh)).mean())
    r["B_valid_flagged_by_testonly"] = float(((lo > 1 - alpha) | (hi < 1 - alpha)).mean())   # "coverage differs from nominal" by test-only CI
    # power against a method whose coverage is delta lower than the guarantee (e.g. a non-exchangeable score)
    for delta in (0.01, 0.02, 0.03):
        V2 = np.clip(V - delta, 0, 1); C2 = rng.binomial(m, V2); lo2, hi2 = wilson(C2, m)
        r[f"B_power_bb_d{delta}"] = float(((C2 / m < bl) | (C2 / m > bh)).mean())
        r[f"B_power_testonly_d{delta}"] = float(((lo2 > 1 - alpha) | (hi2 < 1 - alpha)).mean())
    # Q-C: R independent calibration draws, each with m test points: CI for T from (i) pooled Wilson (iid points), (ii) across-draw t interval
    for R in (10, 50):
        Vr = rng.beta(k, n + 1 - k, (2000, R)); Cr = rng.binomial(m, Vr)
        lo_p, hi_p = wilson(Cr.sum(1), R * m)
        mean = (Cr / m).mean(1); se = (Cr / m).std(1, ddof=1) / np.sqrt(R); q = tdist.ppf(0.975, R - 1)
        r[f"C_pooled_contains_T_R{R}"] = float(((lo_p <= T) & (T <= hi_p)).mean())
        r[f"C_acrossdraw_contains_T_R{R}"] = float(((mean - q * se <= T) & (T <= mean + q * se)).mean())
        r[f"C_pooled_width_R{R}"] = float((hi_p - lo_p).mean()); r[f"C_acrossdraw_width_R{R}"] = float((2 * q * se).mean())
    rows.append(r)
df = pd.DataFrame(rows); df.to_csv("results/c3_ci_study.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(df[(df.alpha == 0.1)][["n_cal", "m_test", "target_overdraw", "sd_V", "sd_binom", "A_testonly_contains_T", "B_valid_outside_bb_band", "B_valid_flagged_by_testonly", "C_pooled_contains_T_R10", "C_acrossdraw_contains_T_R10"]].round(3).to_string())
