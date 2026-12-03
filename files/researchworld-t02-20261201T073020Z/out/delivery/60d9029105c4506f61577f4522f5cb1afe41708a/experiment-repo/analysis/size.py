"""Compute-size estimate for candidate main grids from MEASURED effective ms/model-step (pilot1/2 on the saturated host,
including evaluation; see results/pilot*/ and results/steptime/). Steps-per-run are a coarse region model from the pilot
(R2 ~1.5k steps; delayed ~6k; no-generalisation/no-fit = budget); factor-2 safety is reported separately."""
import numpy as np
MS = {6: 5, 8: 5, 11: 6, 16: 8, 23: 10, 32: 12, 45: 15, 64: 20, 91: 30, 128: 45, 181: 85, 256: 150}   # ms / model-step, effective
def steps(d, n, budget):
    edge = 45 * (n / 1404) ** 3
    if d < 9 and n < 1900: return budget            # no-fit (R1) runs go to the budget
    if n < 1000 and d < 28: return budget           # fits, never generalises within budget (R4)
    if n < 700: return budget
    if d >= edge: return min(budget, 6000)          # delayed
    return 1500                                     # joint
def real_cost(ds, fs, S, budget=30000, p=53, mask=None):
    tot = 0.0; runs = 0
    for d in ds:
        for f in fs:
            if mask and not mask(d, f): continue
            n = round(f * p * p); tot += S * steps(d, n, budget) * MS[d] / 1e3; runs += S
    return tot / 3600, runs
def mem_cost(ds, ns, S, budget=20000):
    tot = 0.0; runs = 0
    for d in ds:
        for n in ns:
            # fits when n < M(d) ~ 1300*(d/23); fit takes ~ 200-3000 steps; else budget
            st = 1500 if n < 1300 * (d / 23) else budget
            tot += S * st * MS[d] / 1e3; runs += S
    return tot / 3600, runs
if __name__ == "__main__":
    ds = [8, 11, 16, 23, 32, 45, 64, 91, 128, 181, 256]
    fs = [.3, .35, .4, .45, .5, .55, .6, .65, .7, .8]
    mask = lambda d, f: not ((d >= 128 and f < .4) or (d >= 181 and f < .5) or (d <= 11 and f < .5) or (d <= 8 and f > .6))
    for S in (6, 10):
        h, r = real_cost(ds, fs, S, mask=mask); print("regime map S=%d: %d runs, %.1f CPU-h" % (S, r, h))
    h, r = mem_cost([8, 11, 16, 23, 32, 45, 64], [300, 420, 600, 840, 1200, 1700, 2400], 6); print("M: %d runs %.1f CPU-h" % (r, h))
